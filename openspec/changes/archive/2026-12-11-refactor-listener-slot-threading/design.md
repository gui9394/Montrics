# Design

## Context

Veja `proposal.md - Why`. Hoje `PollingSlot` gerencia thread, `Lock`, `time.monotonic()` e `stale_timeout`, enquanto `VulkanFrameMonitor` ainda gerencia `threading.Thread`, `threading.Lock`, `_running`, `start()`/`stop()` e timeout com `time.time()`.

## Goals / Non-Goals

**Goals:**
- Tornar `VulkanFrameMonitor` 100% livre de threads e locks, focado em socket UDP + parsing para `FrameTelemetry` e `dict`.
- Concentrar no `ListenerSlot` a thread daemon, o `threading.Lock()`, o ciclo `open()`/`receive()`/`close()` e o `idle_timeout` de `2.0s` usando `time.monotonic()`.
- Manter `FrameTelemetry` e `FrameMonitor` consistentes com `CpuTelemetry`, `MemoryTelemetry`, `GpuTelemetry` e `NetworkTelemetry`.

**Non-Goals:**
- Expor `idle_timeout` no `config.yml` (mantém-se `2.0s` padrão no `ListenerSlot`).
- Alterar o protocolo UDP da Vulkan Layer ou o payload enviado ao ESP32.

## Decisions

### 1. Contrato `ListenerProvider` em `service/hardware_monitor/base.py`
- **Decisão**: Criar a classe abstrata `ListenerProvider(ABC)` com os métodos `open() -> None`, `receive() -> Optional[Dict[str, Any]]`, `close() -> None` e `zero_payload() -> Dict[str, Any]`.
- **Racional**: Espelha o papel de `TelemetryProvider` para provedores baseados em eventos: o provedor encapsula apenas I/O e parsing, enquanto o slot gerencia concorrência.
- **Alternativa considerada**: Manter `start()`/`stop()` no provedor e apenas mover o timeout para o `ListenerSlot`; descartada porque ainda deixaria boilerplate de `threading.Thread` e `Lock` duplicado em cada novo listener.

### 2. Ciclo de parada sem travamento (`close()` desbloqueando `receive()`)
- **Decisão**: Em `ListenerSlot.request_stop()`, definir `self._running = False` e chamar `self.provider.close()` (fechando o socket UDP no `VulkanFrameMonitor`) antes de `join(timeout=...)`.
- **Racional**: Como `receive()` bloqueia em `sock.recvfrom(1024)` com timeout de `0.5s`, fechar o socket no `request_stop()` interrompe a espera imediatamente durante o shutdown.
- **Alternativa considerada**: Esperar apenas o `sock.settimeout(0.5)` expirar sem fechar no `request_stop()`; descartada por atrasar até 500 ms o encerramento de cada listener.

### 3. Exposição de `FrameTelemetry` no `VulkanFrameMonitor`
- **Decisão**: `VulkanFrameMonitor` implementa `FrameMonitor(ListenerProvider)` com `parse_payload(raw_str) -> FrameTelemetry`, `receive_telemetry() -> Optional[FrameTelemetry]` e `receive() -> Optional[Dict[str, Any]]` (convertendo `FrameTelemetry` para o dicionário canônico).
- **Racional**: Mantém simetria com `CpuMonitor`, `MemoryMonitor`, `GpuMonitor` e `NetMonitor` (todos possuem dataclass de telemetria + método que converte para `dict`), além de permitir testar parsing diretamente sem socket ou thread.

## Risks / Trade-offs

- **Socket fechado enquanto `receive()` está em `recvfrom()`**: No momento do `stop()`, `recvfrom()` pode lançar `OSError`/`EBADF` → Mitigação: `ListenerSlot._listen_loop` trata exceções quando `not self._running` encerrando o loop silenciosamente, e `VulkanFrameMonitor.receive()` retorna `None` caso `self.sock is None`.
- **Atualização de testes existentes em `test_vulkan_layer.py`**: Testes antigos acessavam `monitor._lock` e `monitor.last_update` diretamente → Mitigação: migrar testes unitários de parsing para chamada síncrona direta em `VulkanFrameMonitor` e testes de thread/socket/timeout para `ListenerSlot`.
