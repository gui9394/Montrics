# Proposal

## Why

O Montrics combina três toolchains distintas (`gcc`/multilib/Vulkan 32 e 64 bits, Python/Poetry e PlatformIO ESP32), enquanto o host do desenvolvedor usa Podman rootless e não deve manter dependências de desenvolvimento instaladas localmente. Criar um DevContainer unificado elimina o bloqueio de compilação da `vulkan_layer/` (tarefa 4.2 pendente em `harden-protocol-daemon-and-layer`) e prepara um ambiente reprodutível para a otimização de memória do ESP32.

## What Changes

- Adicionar `.devcontainer/Dockerfile` baseado em Ubuntu 24.04 LTS com todas as toolchains de desenvolvimento: `build-essential`, `gcc-multilib`, `libvulkan-dev`, Python 3, Poetry e PlatformIO CLI (`pio`).
- Adicionar `.devcontainer/devcontainer.json` configurado para **Podman rootless** (`--userns=keep-id`, `--security-opt=label=disable`, `--group-add=keep-groups`), extensões recomendadas (Python, C/C++, PlatformIO), sincronização inicial do ambiente `service/.venv` e estratégia segura para acesso USB serial do ESP32 sem impedir a inicialização do container quando a placa estiver desconectada.
- Atualizar `vulkan_layer/install.sh` para detectar execução dentro de container (`/.dockerenv` ou `/run/.containerenv`), compilando diretamente via `make` sem depender de `toolbox`, e separando/protegendo a cópia para `~/.local/share/vulkan/implicit_layer.d` (com mount opcional ou execução simples de cópia no host).
- Documentar o fluxo de uso do DevContainer (build, testes, upload USB do ESP32 e instalação da Vulkan Layer) no `README.md`.

## Capabilities

### New Capabilities
<!-- Nenhuma capability de produto adicionada; trata-se exclusivamente de infraestrutura/ferramental de desenvolvimento (skip_specs: true). -->

### Modified Capabilities
<!-- Nenhuma capability de especificação de produto modificada. -->

## Impact

- **Ambiente de desenvolvimento:** novos arquivos `.devcontainer/Dockerfile` (incluindo `fonts-dejavu-core` para testes de fontes) e `.devcontainer/devcontainer.json`.
- **Scripts, build e documentação:** `vulkan_layer/install.sh`, `firmware/ESP32-2432S028/platformio.ini` (fixação de `platform = espressif32 @ ^6.9.0` compatível com `TFT_eSPI`), `README.md` e `firmware/ESP32-2432S028/README.md`.
- **Fora de escopo:** alterações funcionais no código C++/Python/C do daemon, do firmware ESP32 ou da camada Vulkan, bem como criação de múltiplos DevContainers separados ou suporte a Docker Desktop/Windows.
