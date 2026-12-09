# Proposal

## Why

Hoje o `HardwareMonitor` coleta CPU/RAM, GPU, Frame e Rede de forma sequencial em uma única thread de polling e expõe uma tupla fixa para o `SerialDevice`. Se qualquer leitura de hardware (`sysfs`, `hwmon`, `psutil`) bloquear ou atrasar, todas as demais métricas congelam juntas; além disso, a arquitetura rígida impede monitorar múltiplos dispositivos do mesmo tipo (múltiplas GPUs, múltiplos sockets de CPU ou múltiplas interfaces de rede separadas) e ainda usa `config.toml`, enquanto layouts já utilizam YAML.

## What Changes

- **BREAKING** Migração direta da configuração do daemon de `~/.config/Montrics/config.toml` para `~/.config/Montrics/config.yml`, utilizando `pyyaml` padrão (`yaml.safe_load`) e mapa `monitors:` onde a chave de cada entrada é o `id` único do monitor.
- **BREAKING** Separação de memória (`type: memory`) do provedor de CPU (`type: cpu`, com suporte a `socket_id` por pacote físico via `psutil.cpu_times(percpu=True)` + topologia Linux) para viabilizar sistemas multi-socket sem duplicar RAM/Swap nem causar corrida de estado global no `psutil`.
- Introdução de camada composicional de execução e resiliência no `HardwareMonitor` via `MonitorRegistry`, `PollingSlot` (uma thread daemon isolada *single-flight* por monitor de polling, com `stale_timeout` zerando apenas a contribuição do monitor travado) e `ListenerSlot` (para monitores baseados em eventos como `vulkan_frame`).
- **BREAKING** Evolução do pacote `data` no protocolo MessagePack para objetos aninhados por `id` do monitor (`{"type": "data", "cpu": {...}, "ram": {...}, "gpu": {...}, "net": {...}, "frame": {...}}`), mantendo unidades canônicas inteiras e tornando o `SerialDevice` agnóstico às métricas declaradas.
- Adição de timeouts defensivos pontuais: `write_timeout` na abertura da porta serial em `SerialDevice` e `timeout` na chamada `lspci` em `AmdLinuxGpuDeviceFinder`.
- Evolução do parser de expressões no firmware ESP32 (`ui_expression.cpp` e `ui_binding_manager.cpp`) e em `scripts/preview_layout.py` para suportar caminhos com notação de ponto (`<id>.<prop>`) sem alocações temporárias de `String` no hot-path de atualização do firmware.
- Atualização dos 4 layouts do repositório (`default_320x240`, `default_240x320`, `grid_320x240`, `grid_6_320x240`), seus PNGs de preview e `scripts/test_sender.py` para o novo schema aninhado.

### Out of Scope

- Migração automática ou compatibilidade retroativa com arquivos `config.toml` legados ou com layouts antigos baseados em chaves planas (`cpu_use`, `gpu_use`, etc.).
- Criação de loader YAML customizado para rejeitar chaves duplicadas no arquivo (usa-se `yaml.safe_load` padrão e validação programática dos IDs).
- Monitoramento granular por núcleo/thread individual de CPU (escopo de CPU múltipla é exclusivamente por socket físico `socket_id`).
- Novos drivers de GPU (ex.: NVIDIA/Intel) ou novos protocolos de transporte além da serial USB atual.
- Interface Web/REST para edição de `config.yml`.

## Capabilities

### New Capabilities

_(Nenhuma capability isolada nova; todas as evoluções ampliam capabilities existentes do sistema.)_

### Modified Capabilities

- `daemon-config`: Troca direta de `config.toml` para `config.yml` com estrutura `device`, `hardware` (`poll_interval`, `stale_timeout`) e mapa `monitors` indexado pelo `id` do monitor com validação de identificadores.
- `telemetry-collection`: Isolamento de execução por monitor (`PollingSlot`/`ListenerSlot` via `MonitorRegistry`), política de `stale_timeout` zerando apenas o monitor travado, separação de `memory` e suporte a múltiplas instâncias (`cpu` por `socket_id`, `amd_gpu`, `net`, `vulkan_frame`).
- `serial-protocol`: Atualização do pacote `data` para estrutura aninhada por `id` do monitor (`SerialDevice` agnóstico), referência de porta fixa em `config.yml` e adição de `write_timeout` na serial.
- `dynamic-layout-engine`: Suporte a caminhos com notação de ponto (`<id>.<prop>`) no firmware ESP32 e em `scripts/preview_layout.py`, além da atualização dos 4 layouts padrão e de `scripts/test_sender.py`.

## Impact

- `service/config/` (`manager.py`, `models.py`)
- `service/hardware_monitor/` (`hardware_monitor.py`, `cpu/`, `gpu/`, `net/`, `frame/`, novo provedor `memory/` e slots/registry)
- `service/device/serial_device.py`
- `service/tests/` (atualização de testes existentes e novos testes para config YAML, slots/timeout, multi-socket e payload aninhado)
- `firmware/ESP32-2432S028/src/ui/` (`ui_expression.h`, `ui_expression.cpp`, `ui_binding_manager.cpp`)
- `layouts/*/layout.yml`, `layouts/*/preview*.png`, `scripts/preview_layout.py`, `scripts/test_sender.py`
