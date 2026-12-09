# Design

## Context

Veja `proposal.md - Why` para a motivação. No estado atual, `HardwareMonitor` executa `cpu`, `gpu`, `frame` e `net` sequencialmente em uma única thread de polling e expõe uma tupla rígida para `SerialDevice`, enquanto `ConfigManager` persiste `~/.config/Montrics/config.toml`. No firmware ESP32-2432S028 (sem PSRAM, buffer RX `49152` bytes, `JsonDocument` efêmero por pacote em `SerialService_Update`), `ui_expression.cpp` e `scripts/preview_layout.py` aceitam apenas identificadores simples `[A-Za-z_][A-Za-z0-9_]*` com lookup direto no nível raiz.

## Goals / Non-Goals

**Goals:**
- Isolar falhas e travamentos de coleta por monitor no `HardwareMonitor` via composição (`PollingSlot` e `ListenerSlot`), zerando apenas o monitor expirado após `stale_timeout`.
- Permitir declarar múltiplas instâncias configuráveis por `id` no `config.yml` (`cpu` por `socket_id`, `memory`, `amd_gpu`, `net`, `vulkan_frame`).
- Suportar resolução de caminhos aninhados com notação de ponto (`<id>.<prop>`) no firmware ESP32 sem alocações temporárias no loop de atualização e no `scripts/preview_layout.py`.
- Adicionar timeouts defensivos na porta serial (`write_timeout`) e na consulta opcional `lspci`.

**Non-Goals:**
- Migrar ou ler automaticamente arquivos `config.toml` antigos.
- Usar `asyncio` ou `multiprocessing` no daemon (threads daemon *single-flight* por monitor atendem sem overhead de IPC).
- Criar loader YAML customizado para rejeitar chaves duplicadas (usa-se `yaml.safe_load` padrão).
- Suportar expressões arbitrárias além de caminhos `<id>.<prop>`, operações lineares e soma/subtração entre dois caminhos.

## Decisions

### 1. Configuração em YAML com `id` como chave de `monitors`
- **Decisão**: Trocar diretamente para `~/.config/Montrics/config.yml` com seções `device`, `hardware` (`poll_interval`, `stale_timeout`) e `monitors: { <id>: { type: ..., ... } }`.
- **Racional**: Unifica a sintaxe com `layout.yml` (reaproveitando `pyyaml`), torna o `id` obrigatório e estrutural na declaração do monitor e espelha exatamente a estrutura do pacote `data`.
- **Alternativa considerada**: Lista de objetos `[{id: ...}]` em YAML ou manter `config.toml`; descartada por exigir validação extra de duplicidade em lista ou manter dois formatos de configuração no projeto.

### 2. Composição (`TelemetryProvider` + `PollingSlot`/`ListenerSlot` via `MonitorRegistry`)
- **Decisão**: Manter os provedores de hardware (`CpuSocketProvider`, `MemoryProvider`, `AmdGpuProvider`, `NetProvider`, `VulkanFrameProvider`) como classes focadas exclusivamente em coleta (`collect() -> dict`, `zero_payload() -> dict` e `start()`/`stop()` apenas no listener), encapsulados pelo `MonitorRegistry` em `PollingSlot` ou `ListenerSlot` sob uma interface comum `MonitorSlot` (`start()`, `stop()`, `get_telemetry()`).
- **Racional**: Evita acoplar lógica de concorrência/threads/timeout por herança dentro de cada provedor, facilita testes unitários síncronos dos provedores e separa a semântica de "travamento com `WARNING`" (`PollingSlot` excedendo `stale_timeout`) da semântica de "ausência normal de jogo" (`ListenerSlot` do `VulkanFrameMonitor` zerando após 2s sem UDP).
- **Alternativa considerada**: Hierarquia `ComponentMonitor -> PollingMonitor / ListenerMonitor` herdada pelos provedores ou `ThreadPoolExecutor` compartilhado; descartadas porque herança mistura coleta com lifecycle de thread e um pool pequeno poderia sofrer starvation se múltiplos drivers travarem no kernel.

### 3. Coleta de CPU por socket (`socket_id`) com leitura stateless + separação de `memory`
- **Decisão**: Separar `type: memory` (`use`, `swap` em MB) do provedor `type: cpu` (`use`, `clock`, `temp` por `socket_id`), e calcular uso de CPU por socket via `psutil.cpu_times(percpu=True)` + `/sys/devices/system/cpu/cpu*/topology/physical_package_id` com histórico `_prev_times` local por instância.
- **Racional**: `psutil.cpu_percent(interval=None)` mantém estado global compartilhado no módulo `psutil`, causando corrida entre múltiplas instâncias concorrentes de CPU. Além disso, RAM/Swap pertencem ao host e não devem ser duplicados por socket.
- **Alternativa considerada**: Proteger `psutil.cpu_percent` com lock global; descartada pois leituras em tempos distintos por threads independentes ainda distorceriam os deltas entre sockets.

### 4. Payload `data` aninhado por `id` e resolução zero-alocação no ESP32
- **Decisão**: O pacote `data` passa a emitir `{"type": "data", "<id>": { ... }}` com `SerialDevice` agnóstico ao schema interno dos monitores. No firmware (`ui_expression.cpp` e `ui_binding_manager.cpp`), identificadores aceitam `.` e um helper resolve caminhos segmentados diretamente sobre `JsonVariantConst` iterando ponteiros `const char*` sem criar `String` temporária no hot-path `UIBinding_ApplyData`.
- **Racional**: Em MessagePack, objetos aninhados evitam repetir o prefixo `<id>_` em cada campo (impacto mínimo em banda/buffer RX de `49152` bytes) e o `JsonDocument` é efêmero por frame na `serialTask`. A travessia por ponteiro evita fragmentação de heap no ESP32 sem PSRAM.
- **Alternativa considerada**: Chaves planas `<id>_<prop>`; descartada para ter estrutura limpa para múltiplas instâncias e alinhada ao mapa `monitors:` do `config.yml`.

## Risks / Trade-offs

- **Syscall presa em estado `D` no kernel Linux**: Uma thread de `PollingSlot` bloqueada em `sysfs` não pode ser morta por timeout em Python → Mitigação: como cada monitor usa thread `daemon=True` isolada *single-flight*, os demais monitores continuam operando, `get_telemetry()` retorna `zero_payload()` após `stale_timeout` e o `stop()` sinaliza parada antes de `join(timeout=...)` sem travar o shutdown do processo.
- **Quebra de compatibilidade com `config.toml` e layouts planos antigos**: Usuários com arquivos legados precisariam ajustá-los → Mitigação: aceitável conforme escopo direto acordado (`config.yml` padrão gerado automaticamente na primeira execução e todos os 4 layouts + scripts do repositório atualizados na mesma entrega).
- **Falha de configuração de um monitor na inicialização**: Um `type` inválido, `id` inválido ou `gpu_id` ambíguo deve falhar de forma visível e segura → Mitigação: validar `monitors` no carregamento e registrar erros claros no log com os dispositivos/IDs disponíveis.
