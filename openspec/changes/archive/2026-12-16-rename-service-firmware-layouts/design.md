# Design

## Context

Esta change reorganiza três diretórios raiz do repositório (`service/` → `daemon/`, `firmware/` → `device-firmware/`, `layouts/` → `device-layout/`) e alinha pacote Python, alvos do `Makefile`, scripts auxiliares, configuração de IDE/container, documentação e especificações OpenSpec. Veja [proposal.md](proposal.md) para a motivação e o escopo completo.

As restrições aplicáveis são:
- Política estrita de configuração sem fallbacks ou aliases legados para caminhos antigos (`layouts/...`) em `~/.config/Montrics/config.yml`.
- Preservação do código C++ interno do firmware (`SerialService`, `serial_service.cpp`, `serial_service.h`) e do histórico arquivado em `openspec/changes/archive/`.
- Suíte Python (`pytest`), builds C/C++ e `openspec validate --all --strict` continuam sendo o gate de verificação do projeto (`make check`).

## Goals / Non-Goals

**Goals:**
- Executar a renomeação dos diretórios raiz preservando o histórico Git e mantendo todas as referências de código, scripts, testes, build e documentação consistentes.
- Atualizar `daemon/pyproject.toml` (`name = "montrics-daemon"`), sincronizar `daemon/poetry.lock` e reconstruir `daemon/.venv` para que `poetry -C daemon run ...` e `daemon/.venv/bin/python` funcionem sem apontamentos residuais para `service/`.
- Atualizar `DaemonConfig` e `SerialDevice` para o novo default `device-layout/default_320x240/layout.yml` e cobrir todos os layouts e caminhos nos testes automatizados.

**Non-Goals:**
- Migrar ou interceptar automaticamente valores `layouts/...` presentes em `~/.config/Montrics/config.yml` de usuários existentes.
- Refatorar módulos internos do daemon, scripts além dos caminhos afetados, ou símbolos C++ do firmware.
- Revalidar ou reexecutar testes manuais de hardware descritos em `daemon-frame-capture/ACCEPTANCE.md` e `docs/serial-smoke.md`.

## Decisions

### 1. Movimentação de diretórios e tratamento de artefatos não rastreados (`.venv`, `.pio`, caches)
- **Decisão:** Mover arquivos rastreados com `git mv` (`service` → `daemon`, `firmware` → `device-firmware`, `layouts` → `device-layout` e `docs/service-architecture.md` → `docs/daemon-architecture.md`). Caso diretórios não rastreados (`service/.venv`, `service/.pytest_cache`, `firmware/ESP32-2432S028/.pio`, `__pycache__`) permaneçam na origem após `git mv` ou sejam movidos manualmente, remover `.venv` antigo em vez de reaproveitá-lo e recriar `daemon/.venv` via Poetry; para `.pio`, mover ou limpar e deixar o `pio run` recompilar conforme o cache do ambiente.
- **Racional:** Virtualenvs Python gravam o caminho absoluto de criação nos scripts em `.venv/bin/*` e metadados de pacote (`montrics-service`). Reaproveitar o `.venv` de `service/` causaria falhas sutis ou referência ao nome de pacote antigo. Além disso, `poetry.lock` armazena `content-hash` de `pyproject.toml`, exigindo atualização do lock (`poetry -C daemon lock`) antes de `poetry -C daemon sync`.
- **Alternativas consideradas:** Editar shebangs manualmente no `.venv` antigo (rejeitado por ser frágil e não atualizar metadados do pacote `montrics-daemon`).

### 2. Default estrito de `layout_file` sem fallback legado
- **Decisão:** Atualizar diretamente `DeviceConfig.layout_file` em `daemon/config/models.py` e o fallback de string vazia em `SerialDevice.get_layout_payload()` (`daemon/device/serial_device.py`) para `"device-layout/default_320x240/layout.yml"`, sem reescrita em runtime de valores `"layouts/..."` lidos de `~/.config/Montrics/config.yml`.
- **Racional:** Alinhado à decisão do usuário e à convenção estabelecida do repositório (`decisions/remocao-estrita-vulkan-frame-sem-alias.md`), evitando lógica implícita de compatibilidade que mascara configurações desatualizadas.
- **Alternativas consideradas:** Mapear prefixo `layouts/` → `device-layout/` em runtime com `WARNING` (rejeitado explicitamente fora de escopo).

### 3. Renomeação simétrica de alvos no `Makefile` e escopo da documentação
- **Decisão:** Renomear `firmware-esp32-2432s028-{build,flash,monitor,clean}` para `device-firmware-esp32-2432s028-{build,flash,monitor,clean}` e `layout-preview{,-all}` para `device-layout-preview{,-all}`, atualizando `.PHONY`, `build`, `clean`, `PIO_DIR`, `LAYOUT`, comandos `poetry -C daemon`, `daemon/.venv/bin/python` e o loop `device-layout/*/layout.yml`. Atualizar também todos os documentos ativos (`README.md`, `docs/daemon-architecture.md`, `docs/layout.md`, `docs/serial-smoke.md`, `device-firmware/ESP32-2432S028/README.md`) e `openspec/config.yaml`. Em `daemon-frame-capture/ACCEPTANCE.md`, atualizar as instruções de comando correntes (`poetry -C daemon run pytest`, referência ao diretório `daemon/`) preservando intactas as linhas literais de log histórico emitidas nas execuções de dezembro de 2026.
- **Racional:** Mantém consistência total entre nomes de pastas e alvos do `Makefile` sem falsificar logs históricos literais de aceite já registrados.
- **Alternativas consideradas:** Manter aliases legados no `Makefile` para os alvos antigos (rejeitado por duplicar a interface pública do `Makefile` sem pedido do usuário).

### 4. Atualização de `scripts/` e testes Python
- **Decisão:** Atualizar os caminhos em `scripts/preview_layout.py` (`DEFAULT_LAYOUT`, candidatos de fontes e imagens em `device-layout/` e `.pio` sob `device-firmware/ESP32-2432S028`), `scripts/test_sender.py` (`DEFAULT_LAYOUT_PATH`, `_daemon_dir` apontando para `daemon/`, mensagem de erro), `scripts/resize_icons.py` (`ICONS_DIR` sob `device-firmware/ESP32-2432S028/src/icons`) e `daemon/tests/test_serial_device.py` (caminhos `device-layout/...` nos testes de carga e limite de payload). Em `daemon/tests/test_font_converter.py` e `daemon/tests/test_image_converter.py`, ajustar o nome da variável auxiliar `_service_dir` apenas se pertinente ou manter limpo (o cálculo `os.path.dirname(os.path.dirname(...))` já é relativo ao próprio arquivo).
- **Racional:** Garante que os utilitários de linha de comando e a suíte `pytest` funcionem independentemente do diretório de trabalho.

## Risks / Trade-offs

- **Virtualenv antigo residual em `service/` após `git mv`** → Limpar explicitamente `service/` residual caso `.venv` ou `.pytest_cache` impeçam a remoção completa do diretório antigo, e rodar `poetry -C daemon lock && poetry -C daemon sync` para recriar `daemon/.venv`.
- **`~/.config/Montrics/config.yml` existente no host do desenvolvedor com `layouts/...`** → Como não há fallback automático, o daemon real reportará ausência do arquivo de layout até o usuário atualizar `device.layout_file` manualmente.
- **Quebra de comandos/atalhos externos que usam alvos antigos do `Makefile`** → Atualização coordenada em `README.md`, `docs/` e `.vscode/settings.json` / `.devcontainer/devcontainer.json` minimiza confusão no fluxo local.
- **Dependência do DevContainer/PlatformIO para validar build do firmware** → Caso `pio` não esteja instalado nativamente no host fora do container, o alvo `make device-firmware-esp32-2432s028-build` usa o container configurado ou requer `USE_CONTAINER=1` quando disponível.
