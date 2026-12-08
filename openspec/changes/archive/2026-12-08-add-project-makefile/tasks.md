# Tasks

## 1. Implementação do `Makefile` raiz

- [x] 1.1 Criar `Makefile` na raiz com detecção automática de `IN_CONTAINER`, `USE_CONTAINER` (`auto|1|0`), `CONTAINER_CLI` (`podman` / `docker`), `SERIAL_PORT` (`/dev/serial/by-id/...` fallback `/dev/ttyUSB0`), cache PlatformIO (`montrics-pio-cache`), flags específicas de Podman/Docker e alvo padrão `help`, validando sintaxe e saída de `make help`.
- [x] 1.2 Implementar os alvos de container (`dev-image-build`, `dev-shell`), daemon/serviço (`daemon-sync`, `daemon-tests`, `daemon-run`, `daemon-run-mock`), firmware (`firmware-esp32-2432s028-build`, `firmware-esp32-2432s028-flash`, `firmware-esp32-2432s028-monitor`, `firmware-esp32-2432s028-clean`), Vulkan (`vulkan-layer-build`, `vulkan-layer-install`, `vulkan-layer-clean`), layouts (`layout-preview`, `layout-preview-all`), OpenSpec (`spec-validate`) e globais (`build`, `check`, `clean`).

## 2. Documentação e verificação ponta a ponta

- [x] 2.1 Atualizar `README.md` documentando o uso dos principais alvos do `Makefile` (`dev-image-build`, `daemon-tests`, `daemon-run`, `daemon-run-mock`, `firmware-esp32-2432s028-build`, `firmware-esp32-2432s028-flash`, `vulkan-layer-build`, `vulkan-layer-install`, `layout-preview`, `spec-validate`, `check`) e variáveis sobrescrevíveis (`CONTAINER_CLI`, `SERIAL_PORT`, `LAYOUT`, `USE_CONTAINER`).
- [x] 2.2 Testar execução via `make` no host (com `CONTAINER_CLI=podman` e dry-run `-n` simulando `CONTAINER_CLI=docker` e `IN_CONTAINER`), verificando `make help`, `make daemon-tests`, `make firmware-esp32-2432s028-build`, `make vulkan-layer-build`, `make layout-preview`, `make spec-validate` e `make check` sem erros.
