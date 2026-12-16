# Tasks

## 1. Configuração e Remoção do Provedor Legado no Daemon

- [x] 1.1 Remover `"vulkan_frame"` de `SUPPORTED_MONITOR_TYPES` e alterar `default_monitors()["frame"]` para `{"type": "frame_udp", "port": 9881}` em `service/config/models.py`, adicionando testes em `service/tests/test_config.py` para o novo default `frame_udp`, rejeição de `type: vulkan_frame` com `ValueError` e preservação de `test_daemon_config_ignores_unknown_device_keys`.
  files: service/config/models.py, service/tests/test_config.py; deps: none; shared: none; check: (cd service && .venv/bin/pytest tests/test_config.py); manual: no; contract: yes.
- [x] 1.2 Remover `service/hardware_monitor/frame/vulkan_layer.py`, remover `VulkanFrameProvider` de `service/hardware_monitor/__init__.py` e remover `_build_vulkan_frame`, o registro `"vulkan_frame"` e os imports `os`, `DEFAULT_VULKAN_PORT` e `VulkanFrameProvider` em `service/hardware_monitor/hardware_monitor.py`.
  files: service/hardware_monitor/frame/vulkan_layer.py, service/hardware_monitor/__init__.py, service/hardware_monitor/hardware_monitor.py; deps: 1.1; shared: none; check: (cd service && .venv/bin/python -c "from hardware_monitor import HardwareMonitor; from config.models import DaemonConfig; hm = HardwareMonitor(DaemonConfig()); assert 'frame' in hm.components; hm.stop()"); manual: no; contract: no.

## 2. Atualização da Suíte de Testes Python

- [x] 2.1 Remover `service/tests/test_vulkan_layer.py` e atualizar `service/tests/test_payload_contract.py` substituindo `VulkanFrameProvider` por `FrameUdpProvider` (instanciado com `port=0` em `_make_provider`).
  files: service/tests/test_vulkan_layer.py, service/tests/test_payload_contract.py; deps: 1.1, 1.2; shared: none; check: (cd service && .venv/bin/pytest tests/test_payload_contract.py); manual: no; contract: no.
- [x] 2.2 Atualizar `service/tests/test_frame_udp_registry.py` (validar `default_monitors()["frame"] == {"type": "frame_udp", "port": 9881}`, ausência de `"vulkan_frame"` em `SUPPORTED_MONITOR_TYPES`, rejeição de `{"type": "vulkan_frame"}` em `validate_monitors_map` e `ComponentRegistry.create_component`, e `HardwareMonitor(DaemonConfig())` usando `FrameUdpProvider`) e atualizar `service/tests/test_frame_udp_provider.py` (remover a dependência nominal de `MONTRICS_LAYER_PORT` em `test_defaults_without_reading_layer_env`, mantendo a validação com `MONTRICS_CAPTURE_PORT` de que `FrameUdpProvider()` usa porta `9881`).
  files: service/tests/test_frame_udp_registry.py, service/tests/test_frame_udp_provider.py; deps: 1.1, 1.2; shared: none; check: (cd service && .venv/bin/pytest tests/test_frame_udp_registry.py tests/test_frame_udp_provider.py); manual: no; contract: no.

## 3. Remoção da Camada Nativa Legada e Alvos de Build

- [x] 3.1 Remover completamente o diretório `vulkan_layer/` (`Makefile`, `gl_montrics_shim.c`, `install.sh`, `montrics-gl`, `montrics_gl.so`, `montrics_gl_32.so`, `montrics_telemetry.json`, `montrics_telemetry.so`, `montrics_telemetry_32.json`, `montrics_telemetry_32.so` e `vk_montrics_layer.c`).
  files: vulkan_layer/Makefile, vulkan_layer/gl_montrics_shim.c, vulkan_layer/install.sh, vulkan_layer/montrics-gl, vulkan_layer/montrics_gl.so, vulkan_layer/montrics_gl_32.so, vulkan_layer/montrics_telemetry.json, vulkan_layer/montrics_telemetry.so, vulkan_layer/montrics_telemetry_32.json, vulkan_layer/montrics_telemetry_32.so, vulkan_layer/vk_montrics_layer.c; deps: none; shared: none; check: test ! -e vulkan_layer; manual: no; contract: no.
- [x] 3.2 Remover os alvos `vulkan-layer-build`, `vulkan-layer-install` e `vulkan-layer-clean` de `Makefile` e desacoplá-los da lista `.PHONY` e dos alvos `build` e `clean`, mantendo `frame-capture-build`, `frame-capture-clean` e `firmware-esp32-2432s028-*`.
  files: Makefile; deps: 3.1; shared: none; check: make -n build && make -n clean && ! grep -n "vulkan-layer" Makefile; manual: no; contract: no.

## 4. Atualização de Documentação e Contexto OpenSpec

- [x] 4.1 Atualizar `README.md` removendo referências à `vulkan_layer/`, `montrics-gl`, `MONTRICS_LAYER_*`, `MONTRICS_GL_*` e `config.toml`, documentando `daemon-frame-capture/` (com link para `daemon-frame-capture/README.md`), os alvos `frame-capture-build` / `frame-capture-flatpak-build` no `Makefile` e `~/.config/Montrics/config.yml`.
  files: README.md; deps: 3.2; shared: none; check: ! grep -nE "vulkan_layer|montrics-gl|MONTRICS_LAYER|MONTRICS_GL" README.md; manual: no; contract: no.
- [x] 4.2 Atualizar `docs/service-architecture.md` e `openspec/config.yaml` removendo `VulkanFrameProvider`, `vulkan_frame`, `frame/vulkan_layer.py`, `Vulkan Layer (C)` e `vulkan_layer/` do diagrama Mermaid, da tabela de componentes, das notas de arquitetura e do contexto de componentes de `openspec/config.yaml`, refletindo `daemon-frame-capture` e `FrameUdpProvider` (`frame_udp`) como provedor único e padrão.
  files: docs/service-architecture.md, openspec/config.yaml; deps: 1.2; shared: none; check: ! grep -nE "vulkan_layer|vulkan_frame|VulkanFrameProvider" docs/service-architecture.md openspec/config.yaml; manual: no; contract: no.

## 5. Verificação Integrada

- [x] 5.1 Executar a suíte completa de testes Python do daemon, verificar os builds nativos/firmware configurados e validar estritamente as specs e a change OpenSpec.
  files: none; deps: 2.1, 2.2, 3.2, 4.1, 4.2; shared: none; check: (cd service && .venv/bin/pytest tests) && make build && openspec validate --all --strict; manual: no; contract: no.
