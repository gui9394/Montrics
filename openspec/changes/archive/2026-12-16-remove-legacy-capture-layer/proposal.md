# Proposal

## Why

A nova camada de captura baseada no MangoHud (`daemon-frame-capture/` + provedor `frame_udp` / `FrameUdpProvider` na porta UDP `9881`) já foi validada e aceita em jogos Vulkan e OpenGL (inclusive via Steam Flatpak e wrapper `montrics-capture-gl`), substituindo integralmente a camada antiga (`vulkan_layer/`, `gl_montrics_shim.c` e `VulkanFrameProvider`). Como o sistema ainda está em desenvolvimento para uso exclusivo no host do mantenedor e a limpeza manual dos artefatos antigos no host/Flatpak já foi concluída, manter o código C legado, o provedor `vulkan_frame`, os alvos do `Makefile`, os testes e as especificações antigas gera código morto e ambiguidade de configuração.

## What Changes

- **BREAKING** (configuração e registro de monitores): Remover `"vulkan_frame"` de `SUPPORTED_MONITOR_TYPES` em `service/config/models.py` (sem alias nem fallback de compatibilidade retroativa) e alterar `default_monitors()["frame"]` para `{"type": "frame_udp", "port": 9881}`.
- Remover completamente o diretório `vulkan_layer/` (camada Vulkan C `vk_montrics_layer.c`, shim OpenGL `gl_montrics_shim.c`, wrapper `montrics-gl`, manifestos `montrics_telemetry.json` e `montrics_telemetry_32.json`, `Makefile`, `install.sh` e bibliotecas `.so` compiladas).
- Remover `service/hardware_monitor/frame/vulkan_layer.py` (`VulkanFrameProvider` e `DEFAULT_VULKAN_PORT`), remover o export `VulkanFrameProvider` em `service/hardware_monitor/__init__.py` e remover `_build_vulkan_frame` e o registro `"vulkan_frame"` em `service/hardware_monitor/hardware_monitor.py`.
- Remover `service/tests/test_vulkan_layer.py` (preservando a cobertura genérica de `DeviceConfig.from_dict` em `service/tests/test_config.py`) e atualizar `service/tests/test_payload_contract.py`, `service/tests/test_frame_udp_registry.py` e `service/tests/test_frame_udp_provider.py`.
- Remover os alvos `vulkan-layer-build`, `vulkan-layer-install` e `vulkan-layer-clean` do `Makefile` e desacoplá-los dos alvos agregados `build` e `clean`.
- Atualizar a documentação (`README.md`, `docs/service-architecture.md` e o contexto de componentes em `openspec/config.yaml`) para remover referências à camada legada e refletir `daemon-frame-capture/` + `frame_udp` como solução única.

## Capabilities

### New Capabilities
- *(nenhuma)*

### Modified Capabilities
- `vulkan-telemetry-layer`: aposentar completamente a capability removendo todos os seus requisitos (com `retire_capabilities: true` em `.openspec.yaml`).
- `opengl-telemetry-shim`: aposentar completamente a capability removendo todos os seus requisitos (com `retire_capabilities: true` em `.openspec.yaml`).
- `daemon-config`: atualizar o monitor padrão `frame` em `default_monitors()` para `{"type": "frame_udp", "port": 9881}`, remover `Monitor de frames padrão permanece vulkan_frame` e rejeitar `type: vulkan_frame` sem fallback retroativo.
- `telemetry-collection`: remover o requisito `Recepção de telemetria de quadros via UDP` referente ao provedor `vulkan_frame`, atualizar os cenários de expiração/schema para `frame_udp` e registrar a rejeição de `vulkan_frame` no `ComponentRegistry`.

## Impact

- **Camada nativa legada:** remoção integral do diretório `vulkan_layer/`.
- **Serviço Python (`service/`):** `config/models.py`, `hardware_monitor/__init__.py`, `hardware_monitor/hardware_monitor.py`, remoção de `hardware_monitor/frame/vulkan_layer.py` e remoção/atualização dos testes em `service/tests/`.
- **Automação de build (`Makefile`):** remoção dos alvos `vulkan-layer-*` e desacoplamento de `build` e `clean`.
- **Documentação e specs:** `README.md`, `docs/service-architecture.md`, `openspec/config.yaml` e specs `vulkan-telemetry-layer`, `opengl-telemetry-shim`, `daemon-config` e `telemetry-collection`.
- **Fora de escopo:** qualquer modificação na camada `daemon-frame-capture/` (incluindo sua spec `frame-capture-layer`), no firmware `firmware/`, nos layouts `layouts/`, no protocolo serial ou na criação de scripts/tarefas de limpeza de arquivos no host/Steam Flatpak (já executada manualmente pelo usuário).
