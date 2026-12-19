# Proposal

## Why

Atualmente o Montrics exige que o usuário clone o repositório e gerencie manualmente Poetry, bibliotecas Python, scripts de instalação local (`daemon-frame-capture/install.sh`) e permissões de porta serial (`dialout`) para rodar o serviço e a captura de quadros. Empacotar `montrics-daemon` e `montrics-daemon-frame-capture` em `.deb` e `.rpm` via `nfpm` permite instalação direta e reprodutível em distribuições baseadas em Debian/Ubuntu e Fedora/RHEL usando o Python e as dependências nativas do sistema, sem embutir layouts customizáveis nem conflitar com o ambiente de desenvolvimento local ou a extensão Flatpak.

## What Changes

- Adicionar empacotamento unificado `.deb` e `.rpm` via **nfpm** para dois pacotes separados:
  - `montrics-daemon` (`all` / `noarch`): executa com Python do sistema (`#!/usr/bin/python3`) e dependências nativas da distro (`psutil`, `pyserial`, `pyyaml`, `msgpack`, `pillow`), instala os módulos sob o namespace `montrics_daemon` em diretório independente da versão minor do Python (`/usr/lib/montrics-daemon/`), expõe `/usr/bin/montrics-daemon`, registra unit `systemd --user` (`/usr/lib/systemd/user/montrics-daemon.service`) e instala regra `udev` (`/usr/lib/udev/rules.d/70-montrics-serial.rules`) com `TAG+="uaccess"` para os adaptadores USB-serial ESP32/CYD suportados.
  - `montrics-daemon-frame-capture` (`amd64` / `x86_64`): instala `/usr/bin/montrics-capture-gl`, manifestos Vulkan em `/usr/share/vulkan/implicit_layer.d/` (`montrics_capture.json` e `montrics_capture_32.json`) e bibliotecas 64/32-bit em `/usr/lib/montrics-capture/` com layout compatível com `$LIB` tanto no Debian/Ubuntu (`lib/x86_64-linux-gnu`, `lib/i386-linux-gnu`) quanto no Fedora/RHEL (`lib64`, `lib`).
- Refatorar os módulos internos de `daemon/` (`config`, `device`, `hardware_monitor`, `daemon.py`) para o namespace próprio `montrics_daemon.*`, preservando a execução via `poetry -C daemon run ...`, `scripts/test_sender.py` e a suíte `pytest`.
- Não empacotar `device-layout/` nos pacotes `.deb`/`.rpm` e atualizar `SerialDevice.get_layout_payload()` para expandir `~` (`os.path.expanduser`) e resolver caminhos relativos contra `~/.config/Montrics/` (além do CWD e da raiz do repositório), mantendo log de erro claro orientando onde obter o `layout.yml` e configurar `device.layout_file`.
- Adicionar alvos de empacotamento no `Makefile`, instalar `nfpm` (e `g++-multilib` para build completo 32-bit C++) em `.devcontainer/Dockerfile` e atualizar `README.md` e `docs/daemon-architecture.md` com instruções de instalação via pacote e configuração de layouts em `~/.config/Montrics/` ou caminho arbitrário.
- Preservar `daemon-frame-capture/install.sh` intacto para desenvolvimento local no host e preservar o comportamento funcional da extensão Flatpak existente, reorganizando seus arquivos de `daemon-frame-capture/flatpak/` para `daemon-frame-capture/packaging/flatpak/`.

### Fora de escopo

- Publicação em repositórios Fedora COPR, OBS ou Ubuntu PPA (receitas `.spec`/`debian/` nativas).
- Empacotamento do firmware ESP32 ou alterações funcionais na extensão Flatpak do Steam (apenas reorganização de diretório para `daemon-frame-capture/packaging/flatpak/`).
- Assinatura GPG dos pacotes ou pipelines de CI/GitHub Actions.
- Autodescoberta de porta serial/GPU ou hot-reload de layout.

## Capabilities

### New Capabilities
- `linux-packaging`: Empacotamento `.deb` e `.rpm` via `nfpm` para `montrics-daemon` (`all`/`noarch`, namespace `montrics_daemon` em `/usr/lib/montrics-daemon/`, Python do sistema, `systemd --user`, regra `udev` `70-montrics-serial.rules` com `uaccess`, sem `device-layout/` embutido) e `montrics-daemon-frame-capture` (`amd64`/`x86_64`), incluindo receitas YAML unificadas, alvos no `Makefile` e suporte no DevContainer.

### Modified Capabilities
- `daemon-config`: Expansão de `~` e resolução de caminhos relativos de `device.layout_file` contra `~/.config/Montrics/` em `SerialDevice.get_layout_payload()`, com mensagem de erro orientativa quando o arquivo de layout não é encontrado, preservando a ausência de fallback para `layouts/...`.
- `frame-capture-layer`: Adição de contrato de instalação em nível de sistema para o pacote `montrics-daemon-frame-capture` (`/usr/bin/montrics-capture-gl`, `/usr/share/vulkan/implicit_layer.d/montrics_capture*.json` e `/usr/lib/montrics-capture/` com resolução de `$LIB` compatível com Debian e Fedora), mantendo intactos `install.sh` e o comportamento da extensão Flatpak (reorganizada sob `daemon-frame-capture/packaging/flatpak/`).

## Impact

- **Código Python (`daemon/`, `scripts/`):** Reestruturação de pacotes sob `daemon/montrics_daemon/`, atualização de `daemon/pyproject.toml`, imports em `daemon/tests/` e `scripts/test_sender.py`, e atualização de `SerialDevice.get_layout_payload()` em `daemon/montrics_daemon/device/serial_device.py`.
- **Empacotamento e Infraestrutura (`daemon/packaging/`, `daemon-frame-capture/packaging/`, `Makefile`, `.devcontainer/Dockerfile`, `.gitignore`):** Receitas `nfpm`, unit `systemd --user`, regra `udev`, wrapper/manifestos de sistema para `montrics-daemon-frame-capture`, alvos `make` para build de `.deb`/`.rpm` e dependências do DevContainer (`nfpm`, `g++-multilib`).
- **Documentação (`README.md`, `docs/daemon-architecture.md`):** Guia de instalação por pacotes, obtenção/cópia de `device-layout/` para `~/.config/Montrics/` ou qualquer diretório e atualização do diagrama/tabela de módulos do daemon.
