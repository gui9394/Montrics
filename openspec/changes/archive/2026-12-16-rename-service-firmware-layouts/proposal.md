# Proposal

## Why

Os diretórios raiz `service/`, `firmware/` e `layouts/` não refletem com clareza a simetria entre o daemon do host (`daemon/`) e os artefatos embarcados do display (`device-firmware/` e `device-layout/`). Padronizar esses nomes de pasta, o pacote Python, os alvos do `Makefile`, a documentação e os caminhos de configuração alinha a estrutura do repositório ao modelo conceitual atual do Montrics.

## What Changes

- Renomear os diretórios raiz do repositório:
  - `service/` → `daemon/`
  - `firmware/` → `device-firmware/`
  - `layouts/` → `device-layout/`
- Atualizar o nome do pacote Python em `daemon/pyproject.toml` de `montrics-service` para `montrics-daemon` (e atualizar `daemon/poetry.lock`).
- Renomear `docs/service-architecture.md` → `docs/daemon-architecture.md` e atualizar referências internas em documentação (`README.md`, `docs/layout.md`, `docs/serial-smoke.md`, `device-firmware/ESP32-2432S028/README.md`, `daemon-frame-capture/ACCEPTANCE.md`).
- Atualizar o `Makefile`:
  - Caminhos internos (`PIO_DIR := device-firmware/ESP32-2432S028`, `LAYOUT ?= device-layout/grid_6_320x240/layout.yml`, `poetry -C daemon`, `daemon/.venv/bin/python`, glob `device-layout/*/layout.yml`).
  - **BREAKING**: Renomear os alvos `firmware-esp32-2432s028-{build,flash,monitor,clean}` → `device-firmware-esp32-2432s028-{build,flash,monitor,clean}` e `layout-preview{,-all}` → `device-layout-preview{,-all}` (incluindo `.PHONY`, `build` e `clean`).
- Atualizar configurações de ambiente e ferramentas de desenvolvimento: `.devcontainer/devcontainer.json`, `.vscode/settings.json`, `openspec/config.yaml`, `scripts/preview_layout.py`, `scripts/test_sender.py`, `scripts/resize_icons.py` e testes em `daemon/tests/`.
- **BREAKING**: Atualizar o valor padrão de `device.layout_file` em `daemon/config/models.py` e o fallback em `daemon/device/serial_device.py` de `layouts/default_320x240/layout.yml` para `device-layout/default_320x240/layout.yml`, sem fallback ou migração automática para `~/.config/Montrics/config.yml` existentes que ainda apontem para `layouts/...`.

### Out of Scope

- Alterar nomes internos de classes, símbolos ou arquivos C++ no firmware (como `SerialService`, `serial_service.cpp` e `serial_service.h`).
- Alterar arquivos históricos em `openspec/changes/archive/`.
- Adicionar fallback em runtime ou migração automática para chaves `layout_file` legadas (`layouts/...`) em `~/.config/Montrics/config.yml` existentes.
- Alterar caminhos ou alvos de `daemon-frame-capture/` que não referenciam `service/`, `firmware/` ou `layouts/`.

## Capabilities

### New Capabilities

<!-- Nenhuma nova capability é introduzida; apenas atualização dos caminhos canônicos em capabilities existentes. -->

### Modified Capabilities

- `daemon-config`: Atualizar o caminho padrão de `device.layout_file` para `device-layout/default_320x240/layout.yml`, mantendo a política estrita sem fallback legado para `layouts/...`.
- `dynamic-layout-engine`: Atualizar os caminhos dos layouts padrão e em grade de `layouts/...` para `device-layout/...` nos requisitos e cenários da especificação.

## Impact

- **Código e testes Python (`daemon/`, `scripts/`):** `daemon/pyproject.toml`, `daemon/poetry.lock`, `daemon/config/models.py`, `daemon/device/serial_device.py`, `daemon/tests/test_serial_device.py`, `scripts/preview_layout.py`, `scripts/test_sender.py`, `scripts/resize_icons.py`. A `.venv` local em `service/.venv` (não rastreada no git) precisará ser resincronizada em `daemon/.venv` via `poetry -C daemon sync`.
- **Build, IDE e OpenSpec:** `Makefile`, `.devcontainer/devcontainer.json`, `.vscode/settings.json`, `openspec/config.yaml` e specs `daemon-config` e `dynamic-layout-engine`.
- **Documentação:** `README.md`, `docs/daemon-architecture.md` (renomeado de `docs/service-architecture.md`), `docs/layout.md`, `docs/serial-smoke.md`, `device-firmware/ESP32-2432S028/README.md`, `daemon-frame-capture/ACCEPTANCE.md`.
- **Compatibilidade (usuário final):** Instalações existentes com `~/.config/Montrics/config.yml` apontando para `layouts/...` deverão atualizar manualmente o campo `device.layout_file` para `device-layout/...`. Scripts externos ou automações que chamem `make firmware-esp32-2432s028-*` ou `make layout-preview*` deverão usar os novos nomes de alvo.
