# Design

## Context

Veja `proposal.md` para motivação. Atualmente:
- [`.devcontainer/devcontainer.json`](../../../.devcontainer/devcontainer.json) constrói `.devcontainer/Dockerfile` (`ubuntu:24.04` com Poetry em `/opt/poetry`, PlatformIO em `/opt/platformio`, `gcc-multilib`, `libvulkan-dev` e cache em `montrics-pio-cache:/home/ubuntu/.platformio`), com flags Podman rootless (`--userns=keep-id`, `--security-opt=label=disable`, `--group-add=keep-groups`).
- O host Linux do desenvolvedor pode rodar **Podman** ou **Docker**, ou estar **dentro** do DevContainer (onde existem `/.dockerenv` ou `/run/.containerenv`).
- A execução do daemon em container (`poetry -C service run python daemon.py`) exige `--network=host`, `--device=$(SERIAL_PORT):$(SERIAL_PORT)` e mount de `~/.config/Montrics:/home/ubuntu/.config/Montrics`, enquanto a instalação das camadas Vulkan (`vulkan_layer/install.sh --install-only`) precisa escrever em `$HOME/.local/share/vulkan/implicit_layer.d` e Steam Flatpak no **host**.

## Goals / Non-Goals

**Goals:**
- Unificar build, testes, flash USB, daemon, preview e limpeza atrás de um `Makefile` claro e auto-documentado (`make help`).
- Detectar automaticamente ambiente interno vs host e `podman` vs `docker` sem exigir edições manuais de flags pelo usuário.
- Garantir idempotência e rapidez montando o volume `montrics-pio-cache` e respeitando TTY interativo apenas quando presente (`[ -t 0 ]`).

**Non-Goals:**
- Gerar múltiplas `.venv` conflitantes para Python no host; `service/` segue usando a `.venv` Python 3.12 do DevContainer por padrão (com escape `USE_CONTAINER=0` caso o usuário mantenha toolchain nativo).

## Decisions

### 1. Detecção de ambiente (`IN_CONTAINER`, `USE_CONTAINER`, `CONTAINER_CLI`)
- **`IN_CONTAINER`:** `1` se estiver dentro de container (`/.dockerenv` ou `/run/.containerenv`) **com** a toolchain do DevContainer presente (`/opt/platformio/bin/pio` e `/opt/poetry/bin/poetry`, evitando falso positivo em Toolbx/sandboxes); caso contrário `0`.
- **`USE_CONTAINER` (padrão `auto`):**
  - Quando `auto`: usa container se `IN_CONTAINER=0`, e executa direto na shell atual se `IN_CONTAINER=1`.
  - Valores `1` / `0` permitem forçar execução em container ou nativa no host.
- **`CONTAINER_CLI`:** detecta `podman` primeiro e fallback para `docker` (`shell command -v podman ... || command -v docker`), podendo ser sobrescrito (`make daemon-tests CONTAINER_CLI=docker`).
- **`IMAGE_NAME` (padrão `montrics-devcontainer:latest`):** ao rodar `docker build` / `podman build -t montrics-devcontainer:latest`, ambos aceitam `montrics-devcontainer:latest` (no Podman resolve automaticamente para `localhost/montrics-devcontainer:latest`), evitando divergência de prefixo `localhost/` entre Docker e Podman.

### 2. Flags portáveis entre Podman e Docker
- **Base flags:**
  - `podman`: `--userns=keep-id --security-opt=label=disable --group-add=keep-groups`
  - `docker`: `-u $(shell id -u):$(shell id -g) -e HOME=/home/ubuntu` (e ao mapear serial com `--device`, adiciona `--group-add $(shell stat -c '%g' $(SERIAL_PORT) 2>/dev/null || echo dialout)` para acesso sem root à porta USB).
- **Volume cache PlatformIO (`PIO_MOUNT`):** `-v montrics-pio-cache:/home/ubuntu/.platformio` aplicado aos comandos de container para preservar pacotes/toolchains entre runs efêmeros.
- **TTY dinâmico:** `TTY_FLAGS := $(shell [ -t 0 ] && echo "-it" || true)` para que alvos funcionem tanto no terminal do usuário quanto em scripts/automação sem falhar com `"input device is not a TTY"`.

### 3. Resolução da porta serial e execução do daemon (`daemon-run`, `firmware-esp32-2432s028-flash`, `firmware-esp32-2432s028-monitor`, `daemon-run-mock`)
- **`SERIAL_PORT`:** detecta automaticamente na ordem:
  1. Override explícito (`SERIAL_PORT=...` na linha de comando)
  2. `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` se existir no sistema
  3. Primeiro dispositivo `/dev/serial/by-id/*` existente, ou `/dev/ttyUSB0` como fallback
- **`make daemon-run`:** verifica se `$(SERIAL_PORT)` e `$(CONFIG_DIR)` (`$(HOME)/.config/Montrics`) existem, cria `$(CONFIG_DIR)` se necessário e executa `poetry -C service run python daemon.py` com `--network=host`, `--device=$(SERIAL_PORT):$(SERIAL_PORT)` e `-v "$(CONFIG_DIR):/home/ubuntu/.config/Montrics"` (ou direto se `IN_CONTAINER=1` / `USE_CONTAINER=0`).
- **Ações de host puras:** `vulkan-layer-install` (depende de `vulkan-layer-build` e executa `./vulkan_layer/install.sh --install-only` sempre no host) e `spec-validate` (`openspec validate --all --strict`).

### 4. Catálogo de alvos
- Globais: `help` (padrão, extrai comentários `##`), `build`, `check`, `clean`
- `dev-*`: `dev-image-build`, `dev-shell`
- `daemon-*`: `daemon-sync`, `daemon-tests`, `daemon-run`, `daemon-run-mock`
- `firmware-esp32-2432s028-*`: `firmware-esp32-2432s028-build`, `firmware-esp32-2432s028-flash`, `firmware-esp32-2432s028-monitor`, `firmware-esp32-2432s028-clean`
- `vulkan-layer-*`: `vulkan-layer-build`, `vulkan-layer-install`, `vulkan-layer-clean`
- `layout-*`: `layout-preview`, `layout-preview-all`
- `spec-*`: `spec-validate`

## Risks / Trade-offs

- **Imagem DevContainer ainda não construída na primeira execução** → **Mitigation:** alvos que dependem de container podem falhar orientando rodar `make dev-image-build` (ou pré-checar existência da imagem com mensagem clara), sem reconstruir silenciosamente a cada comando.
- **Dispositivo serial desconectado ao rodar `make firmware-esp32-2432s028-flash` / `make daemon-run`** → **Mitigation:** validar `[ -e "$(SERIAL_PORT)" ]` antes de invocar `--device=...` e exibir erro amigável indicando como conectar a placa ou passar `SERIAL_PORT=...`.
- **Diferença de comportamento do Docker Desktop vs Docker Engine Linux com `--network=host` ou USB passthrough** → **Mitigation:** alvo documentado especificamente para Linux (escopo do projeto) com override limpo via variáveis.
