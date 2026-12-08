## 1. Daemon Python (`service/`)

- [x] 1.1 Atualizar `FrameTelemetry` em `service/hardware_monitor/frame/core.py` definindo `fps_app_min: int = 0` e `fps_out_min: int = 0`.
- [x] 1.2 Atualizar `VulkanFrameMonitor` em `service/hardware_monitor/frame/vulkan_layer.py` (`__init__`, `_listen_loop` e `_check_timeout_locked`) para usar `0` como valor padrão, reset de timeout (`> 2.0s`) e aplicar `max(0, int(...))` na leitura de `fps_app_min` e `fps_out_min` do payload UDP.

## 2. Camada Vulkan em C (`vulkan_layer/`)

- [x] 2.1 Atualizar `vulkan_layer/vk_montrics_layer.c` para inicializar `current_fps_app_min = 0` e `current_fps_out_min = 0`, introduzir controle explícito (`has_fps_app_min`) para o fallback em `send_telemetry_locked()` sem usar `-1` e garantir `>= 0` na emissão JSON UDP.

## 3. Testes, Build e Verificação

- [x] 3.1 Atualizar e ampliar os testes em `service/tests/test_vulkan_layer.py` cobrindo estado inicial (`0`), payload UDP sem `fps_*_min` ou com `-1` normalizado para `0`, e expiração de timeout (`> 2.0s`) retornando `0`.
- [x] 3.2 Executar a suíte de testes Python (`make daemon-tests` / `poetry run pytest` em `service/`).
- [x] 3.3 Compilar e instalar a camada Vulkan em 64 bits e 32 bits (`make vulkan-layer-build` e `make vulkan-layer-install`), verificando a ausência de warnings/erros de compilação.
- [x] 3.4 Validar as especificações OpenSpec com `openspec validate --all --strict`.
