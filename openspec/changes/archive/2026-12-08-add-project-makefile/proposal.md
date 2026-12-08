# Proposal

## Why

Hoje os comandos para construir o DevContainer, rodar testes Python (`pytest`), compilar/gravar o firmware ESP32 (`pio run`), compilar/instalar a Vulkan Layer (`vulkan_layer/install.sh`), gerar previews PNG e executar o daemon (`daemon.py`) com `--device`, `--network=host` e volume de configuração ficam espalhados entre documentação, histórico e flags manuais extensas de Podman. Um `Makefile` unificado na raiz do repositório padroniza todos os fluxos de trabalho tanto **dentro** quanto **fora** do DevContainer, abstraindo diferenças entre **Podman** e **Docker**.

## What Changes

- **Novo `Makefile` na raiz do repositório:**
  - Detecção automática de execução **dentro do DevContainer** vs **host** (evitando falso positivo em wrappers como Toolbx), com controle explícito via `USE_CONTAINER=auto|1|0`.
  - Suporte transparente a **Podman** (rootless + SELinux: `--userns=keep-id`, `--security-opt=label=disable`, `--group-add=keep-groups`) e **Docker** (`-u $(id -u):$(id -g)` + mapeamento de grupo serial quando necessário), auto-detectando `CONTAINER_CLI` (`podman` ou `docker`) e permitindo override via variável.
  - Preservação do cache do PlatformIO (`montrics-pio-cache:/home/ubuntu/.platformio`) em builds e uploads efêmeros para evitar re-download de toolchains a cada invocação.
  - Alvos completos para todo o ciclo de desenvolvimento, agrupados por prefixo:
    - **DevContainer (`dev-*`):** `dev-image-build`, `dev-shell`
    - **Daemon / Serviço Python (`daemon-*`):** `daemon-sync`, `daemon-tests`, `daemon-run` (mapeando `--network=host`, `--device=$(SERIAL_PORT):$(SERIAL_PORT)` e `~/.config/Montrics` igual ao fluxo já validado no host), `daemon-run-mock` (`scripts/test_sender.py`)
    - **Firmware ESP32 (`firmware-esp32-2432s028-*`):** `firmware-esp32-2432s028-build`, `firmware-esp32-2432s028-flash`, `firmware-esp32-2432s028-monitor`, `firmware-esp32-2432s028-clean`
    - **Vulkan Layer (`vulkan-layer-*`):** `vulkan-layer-build`, `vulkan-layer-install` (copia os `.so` compilados para o host via `vulkan_layer/install.sh --install-only`), `vulkan-layer-clean`
    - **Layouts (`layout-*`):** `layout-preview`, `layout-preview-all`
    - **OpenSpec (`spec-*`):** `spec-validate` (`openspec validate --all --strict`)
    - **Globais:** `help` (padrão), `build`, `check`, `clean`
- **Documentação (`README.md`):** atualizar a seção de Primeiros Passos para documentar os alvos principais do `Makefile` e variáveis (`CONTAINER_CLI`, `SERIAL_PORT`, `LAYOUT`, `USE_CONTAINER`).

### Out of Scope
- Alterar requisitos funcionais ou código dos módulos `service/`, `firmware/`, `vulkan_layer/` ou dos `layouts/`.
- Alterar o fluxo de instalação da Vulkan Layer (`vulkan_layer/install.sh`), apenas invocá-lo via alvos `vulkan-layer-build`/`vulkan-layer-install`.
- Criar arquivos de CI externo (GitHub Actions / GitLab CI) ou empacotamento `.deb`/Flatpak neste change.

## Capabilities

### New Capabilities
- *(nenhuma — mudança puramente de tooling e documentação, com `skip_specs: true`)*

### Modified Capabilities
- *(nenhuma)*

## Impact

- Arquivos adicionados/atualizados: `Makefile` na raiz do projeto e `README.md`.
- Nenhum impacto de runtime ou protocolo no firmware ESP32, daemon Python ou layer Vulkan.
