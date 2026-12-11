# Proposal

## Why

Atualmente existe uma assimetria na camada de execução de monitores: o `PollingSlot` encapsula thread, `Lock`, `time.monotonic()` e timeout para provedores síncronos, enquanto o `VulkanFrameMonitor` ainda cria e gerencia sua própria `VulkanListenerThread`, `_lock`, `_running` e timeout via `time.time()`. Retirar o controle de thread de dentro do `VulkanFrameMonitor` e movê-lo para o `ListenerSlot` unifica a arquitetura de concorrência, simplifica futuros listeners e torna o provedor UDP puro e mais fácil de testar.

## What Changes

- Introdução do contrato `ListenerProvider` em `service/hardware_monitor/base.py` (com `open()`, `receive()`, `close()` e `zero_payload()`) mantendo `FrameTelemetry` em `service/hardware_monitor/frame/core.py`.
- Refatoração de `VulkanFrameMonitor` (`service/hardware_monitor/frame/vulkan_layer.py`) para um provedor puramente síncrono/sem thread, responsável apenas por abrir/fechar o socket UDP, receber um pacote por chamada (`receive()` / `receive_telemetry()`) e fazer o parsing/sanitização do payload em `FrameTelemetry`.
- Evolução de `ListenerSlot` (`service/hardware_monitor/slots.py`) para gerenciar a thread daemon (`ListenerSlot-<id>`), exclusão mútua (`threading.Lock`), atualização de estado e expiração por `idle_timeout` padrão de `2.0` segundos com `time.monotonic()` (retornando `zero_payload()` sem emitir `WARNING`).
- Atualização do builder `_build_vulkan_frame` em `service/hardware_monitor/hardware_monitor.py` e dos testes em `service/tests/test_vulkan_layer.py` e `service/tests/test_monitor_slots.py`.

### Out of Scope

- Alterações no esquema de configuração `config.yml` (mantém-se `idle_timeout` padrão de `2.0s` no `ListenerSlot`, sem campo obrigatório novo no YAML).
- Alterações na Vulkan Layer C (`vulkan_layer/`) ou no firmware ESP32 (`firmware/`).
- Novos tipos de monitores listener além do `vulkan_frame`.

## Capabilities

### New Capabilities

_(Nenhuma nova capability; a mudança refina a arquitetura interna e os contratos de `telemetry-collection`.)_

### Modified Capabilities

- `telemetry-collection`: Move o controle de thread, exclusão mútua e expiração por `idle_timeout` (`2.0s` via `time.monotonic()`) do `VulkanFrameMonitor` para o `ListenerSlot`, mantendo `FrameTelemetry` exposto no provedor de quadros.

## Impact

- `service/hardware_monitor/base.py`
- `service/hardware_monitor/frame/core.py`
- `service/hardware_monitor/frame/vulkan_layer.py`
- `service/hardware_monitor/slots.py`
- `service/hardware_monitor/hardware_monitor.py`
- `service/tests/test_vulkan_layer.py`
- `service/tests/test_monitor_slots.py`
