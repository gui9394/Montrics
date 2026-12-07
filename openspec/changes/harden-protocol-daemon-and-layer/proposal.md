# Proposal

## Why

O ecossistema Montrics já opera de ponta a ponta, porém apresenta fragilidades operacionais identificadas na análise do código: envio de layout mesmo após falha de handshake, ausência de validação de limite do buffer do firmware (`49152` bytes), seleção fixa de `VulkanFrameMonitor` sem opção para `MangoHudFrameMonitor`, condições de corrida sem lock entre threads nos monitores de frame, I/O síncrono de arquivo dentro do hook de renderização `vkQueuePresentKHR` da Vulkan Layer e a dependência ociosa `fastapi` no `service/pyproject.toml`. Resolver esses pontos garante confiabilidade em produção antes de otimizar a memória do ESP32.

## What Changes

- Remover a dependência não utilizada `fastapi` de `service/pyproject.toml` (e atualizar `service/poetry.lock`).
- Manter a porta serial configurada de forma explícita e fixa via `device_serial_port` em `config.toml` (sem auto-descoberta de portas).
- Garantir que `SerialDevice` só envie configuração de rotação e `layout_config` após handshake confirmado (`device_info`), tratando exceções de decodificação MessagePack durante o fallback `460800 -> 115200` bps e validando o tamanho máximo do frame de layout contra o limite do firmware (`49152` bytes).
- Adicionar opção configurável `frame_source` (`"vulkan"` ou `"mangohud"`) em `DaemonConfig` e conectá-la no `HardwareMonitor`.
- Proteger acesso concorrente aos atributos e `last_update` com `threading.Lock` em `VulkanFrameMonitor` e `MangoHudFrameMonitor`.
- Eliminar o I/O síncrono de log em `vkQueuePresentKHR` (`vulkan_layer/vk_montrics_layer.c`), restringindo logs verbosos a modo opt-in via variável de ambiente `MONTRICS_LAYER_DEBUG=1` fora da seção crítica ou apenas em inicialização/erro.

## Capabilities

### New Capabilities

### Modified Capabilities
- `daemon-config`: adicionar configuração `frame_source` (`vulkan` / `mangohud`) e remover `fastapi` das dependências do serviço.
- `serial-protocol`: manter obrigatoriedade de `device_serial_port` fixa (sem auto-descoberta), exigir confirmação de handshake antes de enviar `config`/`layout_config`, tratar falhas de decodificação no fallback de baud rate e validar o tamanho máximo de payload de layout no host.
- `telemetry-collection`: selecionar o provedor de quadros (`VulkanFrameMonitor` ou `MangoHudFrameMonitor`) via `DaemonConfig` e garantir leitura/escrita thread-safe nos monitores de frame.
- `vulkan-telemetry-layer`: remover escrita síncrona contínua em arquivo (`~/montrics_layer.log`) durante `vkQueuePresentKHR`, mantendo log diagnóstico opcional via `MONTRICS_LAYER_DEBUG`.

## Impact

- **Serviço Python (`service/`):** `pyproject.toml`, `poetry.lock`, `config/models.py`, `device/serial_device.py`, `hardware_monitor/hardware_monitor.py`, `hardware_monitor/frame/vulkan_layer.py`, `hardware_monitor/frame/mangohud.py` e suíte de testes em `service/tests/`.
- **Vulkan Layer (`vulkan_layer/`):** `vk_montrics_layer.c` (recompilação via `Makefile` / `install.sh`).
- **Fora de escopo:** otimização de DRAM/heap no firmware ESP32 (planejada como mudança subsequente), suporte a novas GPUs (NVIDIA/Intel) e qualquer API HTTP/Web UI.
