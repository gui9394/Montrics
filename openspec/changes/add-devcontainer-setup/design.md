# Design

## Context

Veja `proposal.md` para motivação e escopo. O host utiliza **Podman rootless** (tipicamente com SELinux ativo) e não deve manter compiladores, bibliotecas de desenvolvimento ou SDKs instalados localmente. O projeto possui três fluxos de build/execução:
1. `vulkan_layer/Makefile`: compilação 64-bit e 32-bit (`-m32`, `-L/usr/lib/i386-linux-gnu`) consumindo cabeçalhos `<vulkan/vulkan.h>` e `<vulkan/vk_layer.h>`.
2. `service/`: Python >= 3.10 com Poetry, `pyproject.toml` e `poetry.lock` (`service/.venv`).
3. `firmware/ESP32-2432S028/`: PlatformIO (`platformio.ini`, board `esp32dev`, Arduino + `TFT_eSPI`, `LVGL 8.4`, `ArduinoJson 7`).

## Goals / Non-Goals

**Goals:**
- Fornecer um único DevContainer reproduzível baseado em **Ubuntu 24.04 LTS** capaz de compilar `vulkan_layer/` (32 e 64 bits), rodar `pytest` em `service/` e compilar/gravar `firmware/ESP32-2432S028/` com PlatformIO.
- Garantir compatibilidade nativa com **Podman rootless** preservando permissões de arquivo no workspace (`--userns=keep-id`) e evitando bloqueios de SELinux (`--security-opt=label=disable`).
- Permitir inicialização do container mesmo sem o ESP32 conectado na USB, oferecendo caminho claro para acesso serial quando a placa estiver plugada.
- Adaptar `vulkan_layer/install.sh` para funcionar dentro do container sem exigir `toolbox`.

**Non-Goals:**
- Não alterar código-fonte de aplicação (`service/`, `firmware/` ou `vk_montrics_layer.c`).
- Não criar múltiplos `devcontainer.json` separados por subprojeto.
- Não exigir `toolbox` para compilar dentro do DevContainer.

## Decisions

1. **Imagem base Ubuntu 24.04 LTS com toolchains globais em `/opt`:**
   - **Escolha:** Usar `ubuntu:24.04` com `build-essential`, `gcc-multilib`, `libc6-dev-i386`, `libvulkan-dev`, `python3`, `python3-venv`, `git`, `curl`, `udev` e `usbutils`. Instalar **Poetry** e **PlatformIO CLI (`pio`)** em virtualenvs dedicados (`/opt/poetry` e `/opt/platformio`) com symlinks em `/usr/local/bin/`.
   - **Racional:** Evita conflitos com a PEP 668 do Ubuntu 24.04 e disponibiliza `poetry` e `pio` para o usuário não-root (`ubuntu`, UID 1000) sem depender de `$HOME` montado.
   - **Alternativa considerada:** `devcontainer features` de terceiros para Python/PlatformIO. Rejeitada porque o build via `Dockerfile` explícito é mais previsível no Podman rootless e garante cache único de camadas.

2. **Compatibilidade com Podman rootless (`devcontainer.json`):**
   - **Escolha:** Definir `"remoteUser": "ubuntu"`, `"updateRemoteUserUID": false` (pois `--userns=keep-id` já mapeia o UID do host para o container) e `"runArgs": ["--userns=keep-id", "--security-opt=label=disable", "--group-add=keep-groups"]`.
   - **Cache de PlatformIO e `.venv`:** Persistir cache do PlatformIO (`~/.platformio`) em volume nomeado (`montrics-pio-cache`) para evitar re-download de toolchains Xtensa ao recriar o container, mantendo `service/.venv` no workspace (`in-project = true`) sincronizado no `postCreateCommand` com `poetry -C service sync`.

3. **Acesso USB serial do ESP32 sem quebrar startup:**
   - **Escolha:** Não fixar `--device=/dev/ttyUSB0` ativo por padrão em `runArgs`, pois no Podman rootless a ausência física do dispositivo na criação do container aborta a inicialização. Em vez disso, manter `--group-add=keep-groups` + opção comentada/documentada (`"--device=/dev/ttyUSB0"`) para quando for gravar (`pio run -t upload`) ou rodar o daemon conectado, além de suporte a `--install-only` / detecção de container no `vulkan_layer/install.sh`.
   - **Alternativa considerada:** Fixar `--device=/dev/ttyUSB0` em `runArgs`. Rejeitada porque impede abrir o projeto quando o display não está plugado.

4. **Adaptação de `vulkan_layer/install.sh`:**
   - **Escolha:** Detectar ambiente em container (`[ -f /.dockerenv ] || [ -f /run/.containerenv ]`): quando dentro de container, compilar diretamente com `make -C "$SCRIPT_DIR" clean && make -C "$SCRIPT_DIR"` sem exigir `toolbox`; adicionar modo `--build-only` (compila no container) e `--install-only` (apenas copia `.so` e `.json` no host sem precisar de compilador/toolbox no host).

## Risks / Trade-offs

- **Risco:** Usuário com UID diferente de `1000` no host pode ter mismatch com o usuário `ubuntu` (UID `1000`) se `updateRemoteUserUID` estiver desabilitado. → **Mitigação:** Manter `--userns=keep-id` mapeando o usuário do host para o UID padrão ou usar `--userns=keep-id:uid=1000,gid=1000` quando necessário e documentar no `README.md`.
- **Risco:** Build 32-bit (`-m32`) em `vulkan_layer/Makefile` depende de headers e libs i386 corretas. → **Mitigação:** Validar explicitamente `make -C vulkan_layer clean && make -C vulkan_layer` (64 e 32 bits) dentro do DevContainer nas tarefas de verificação.
- **Risco:** Primeira criação do container baixa toolchain Espressif32 (~500 MB+) e pacotes APT. → **Mitigação:** Persistir `~/.platformio` em volume dedicado para builds subsequentes instantâneos.
