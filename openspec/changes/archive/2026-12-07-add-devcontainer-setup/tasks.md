# Tasks

## 1. Definição do DevContainer (`.devcontainer/`)

- [x] 1.1 Criar `.devcontainer/Dockerfile` baseado em `ubuntu:24.04` com `build-essential`, `gcc-multilib`, `libc6-dev-i386`, `libvulkan-dev`, `python3`, `python3-venv`, `git`, `curl`, `udev`, `usbutils`, Poetry (`/opt/poetry`) e PlatformIO CLI (`/opt/platformio`), verificando que `gcc`, `gcc -m32`, `poetry --version` e `pio --version` funcionam para o usuário `ubuntu`.
- [x] 1.2 Criar `.devcontainer/devcontainer.json` configurado para Podman rootless (`--userns=keep-id`, `--security-opt=label=disable`, `--group-add=keep-groups`, `remoteUser: "ubuntu"`, `updateRemoteUserUID: false`), mount de cache `~/.platformio`, extensões recomendadas (`ms-python.python`, `ms-vscode.cpptools`, `platformio.platformio-ide`) e `postCreateCommand` sincronizando `service/.venv` via `poetry -C service sync`.

## 2. Adaptação do Script da Vulkan Layer e Documentação

- [x] 2.1 Atualizar `vulkan_layer/install.sh` para suportar execução direta em container (`/.dockerenv` / `/run/.containerenv`) sem depender de `toolbox`, além das flags `--build-only` e `--install-only`, verificando sintaxe com `bash -n vulkan_layer/install.sh` e execução do build com `./vulkan_layer/install.sh --build-only`.
- [x] 2.2 Documentar no `README.md` (e em `firmware/ESP32-2432S028/README.md`, se aplicável) o uso do DevContainer com Podman rootless, compilação dos 3 módulos (`make`, `pytest`, `pio run`), upload USB serial quando conectado e instalação dos `.so` no host sem dependências de dev.

## 3. Verificação Integrada dentro do DevContainer

- [x] 3.1 Construir a imagem e abrir o workspace no DevContainer (via VS Code Dev Containers ou `devcontainer up`), validar `make -C vulkan_layer clean && make -C vulkan_layer` (gerando `montrics_telemetry.so` e `montrics_telemetry_32.so`), `poetry -C service run pytest tests` e `pio run -d firmware/ESP32-2432S028`.

## Workflow follow-up

- Após concluir a tarefa `3.1` dentro do DevContainer, retornar à change `harden-protocol-daemon-and-layer` para marcar a tarefa `4.2` como concluída e arquivar ambas as changes.
- Na sequência, iniciar a change da frente 2 (otimização de memória no ESP32).
