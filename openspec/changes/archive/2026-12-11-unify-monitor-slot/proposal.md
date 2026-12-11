# Proposal

## Why

O daemon ainda mantém **duas hierarquias paralelas** para o mesmo problema: `TelemetryProvider` (pull, `collect()`) e `ListenerProvider` (push, `open()`/`receive()`/`close()`), produzindo também dois slots (`PollingSlot` e `ListenerSlot`) que reimplementam a mesma thread daemon, o mesmo `Lock`, o mesmo snapshot e a mesma máquina de estados de expiração. Isso duplica lifecycle, diverge nomes de thread e espalha política de timeout por dois lugares.

## What Changes

- **BREAKING** (API interna; consumidor único): `TelemetryProvider` passa a ser o único contrato — `open()`/`close()` concretos no-op, `acquire() -> Optional[Dict[str, Any]]` (pode bloquear; `None` = sem amostra) e `zero_payload()`. `ListenerProvider` é removido.
- `collect()` de `cpu`, `memory`, `amd_gpu` e `net` é renomeado para `acquire()`.
- `VulkanFrameMonitor` expõe `acquire()` (dicionário canônico) e mantém `receive_telemetry() -> Optional[FrameTelemetry]`; `receive()` é removido. `FrameMonitor` passa a herdar de `TelemetryProvider`.
- `MonitorSlot`, `PollingSlot` e `ListenerSlot` são substituídos por **uma classe concreta** `ComponentMonitor` + `ComponentPolicy` (`acquire_pause`, `expiry_timeout`, `log_expiry`), com presets `polling()`/`listening()`. Thread de cada instância: `ComponentMonitor[<id>]`.
- Builders em `hardware_monitor.py` usam os presets; exports de `hardware_monitor/__init__.py` acompanham o rename.
- Testes migrados para o contrato e para a matriz de política do slot único.

## Capabilities

### New Capabilities

_(Nenhuma nova capability; a mudança consolida contratos internos de `telemetry-collection`.)_

### Modified Capabilities

- `telemetry-collection`: slot único `ComponentMonitor` com política (polling × listening) substitui `PollingSlot`/`ListenerSlot`; provedor único com `acquire()` substitui `collect()`/`receive()`; naming das threads e reset por expiração acompanham a política.

## Out of Scope

- Esquema do `config.yml` (`poll_interval`, `stale_timeout`, `idle_timeout` permanecem como hoje).
- Modelo de concorrência: continua **uma thread daemon por slot/instância**; nenhum executor compartilhado.
- Protocolo UDP da Vulkan Layer, firmware ESP32 e lógica de coleta dos provedores.
- Mudança de comportamento observável do payload agregado.

## Impact

- `service/hardware_monitor/base.py`
- `service/hardware_monitor/cpu/core.py`
- `service/hardware_monitor/memory/core.py`
- `service/hardware_monitor/gpu/core.py`
- `service/hardware_monitor/net/core.py`
- `service/hardware_monitor/frame/core.py`
- `service/hardware_monitor/frame/vulkan_layer.py`
- `service/hardware_monitor/slots.py`
- `service/hardware_monitor/hardware_monitor.py`
- `service/hardware_monitor/__init__.py`
- `service/tests/test_hardware_telemetry.py`
- `service/tests/test_net_monitor.py`
- `service/tests/test_monitor_slots.py`
- `service/tests/test_vulkan_layer.py`
