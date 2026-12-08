# Proposal

## Why

O provedor `MangoHudFrameMonitor` não coleta métricas corretamente no ecossistema do projeto e não será mantido. Como a camada Vulkan nativa (`VulkanFrameMonitor` + `vulkan_layer`) já supre a telemetria de quadros de ponta a ponta, manter o provedor MangoHud e a configuração `frame_source` gera código morto, testes e complexidade desnecessários.

## What Changes

- **BREAKING** (configuração): Remover o campo `frame_source` de `DaemonConfig` (`service/config/models.py`), mantendo compatibilidade passiva com arquivos `config.toml` antigos via filtro `DaemonConfig.from_dict`.
- Remover `service/hardware_monitor/frame/mangohud.py` (`MangoHudFrameMonitor`) e `service/tests/test_mangohud.py`.
- Simplificar `HardwareMonitor` (`service/hardware_monitor/hardware_monitor.py`) para usar `VulkanFrameMonitor` diretamente como provedor padrão (mantendo `frame_monitor` opcional no construtor para injeção em testes e `self.frame.stop()` no `stop()`).
- Atualizar `service/tests/test_vulkan_layer.py` e `README.md` removendo referências a `MangoHud` e `frame_source`.

## Capabilities

### New Capabilities

### Modified Capabilities
- `daemon-config`: remover a configuração `frame_source` de `DaemonConfig`.
- `telemetry-collection`: remover a seleção dinâmica entre Vulkan e MangoHud, mantendo `VulkanFrameMonitor` como único provedor padrão e preservando a sincronização thread-safe.

## Impact

- **Serviço Python (`service/`):** `config/models.py`, `hardware_monitor/hardware_monitor.py`, remoção de `hardware_monitor/frame/mangohud.py` e `tests/test_mangohud.py`, atualização de `tests/test_vulkan_layer.py`.
- **Documentação:** `README.md`.
- **Fora de escopo:** alterações na camada C `vulkan_layer/`, no `VulkanFrameMonitor` ou no firmware ESP32; também fica preservada a classe abstrata `FrameMonitor` em `hardware_monitor/frame/core.py`.
