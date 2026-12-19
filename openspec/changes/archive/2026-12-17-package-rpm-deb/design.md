# Design

## Context

O projeto conta atualmente com o daemon Python em `daemon/` (gerenciado via Poetry, com pacotes de topo `config`, `device`, `hardware_monitor` e entrypoint `daemon.py`) e a camada nativa C/C++ em `daemon-frame-capture/` (compilada em 64 e 32 bits pelo `daemon-frame-capture/Makefile`, instalada localmente por `install.sh` em `~/.local/` e empacotada separadamente para Steam Flatpak em `daemon-frame-capture/packaging/flatpak/`, migrada de `daemon-frame-capture/flatpak/`). Ver `proposal.md` para a motivação e escopo completo.

Principais restrições técnicas:
- A mesma receita `nfpm` precisa gerar `.deb` (Debian/Ubuntu) e `.rpm` (Fedora/RHEL) funcionais com dependências nativas corretas de cada distro.
- `montrics-daemon` não pode depender da versão minor do Python (`/usr/lib/python3.X/...`) nem exigir `virtualenv`/`pip` do usuário.
- Nenhum pacote deve embutir `device-layout/`, pois os layouts são customizáveis pelo usuário.
- `montrics-daemon-frame-capture` precisa resolver `$LIB` corretamente via `ld.so` em Debian/Ubuntu (`lib/x86_64-linux-gnu`, `lib/i386-linux-gnu`) e Fedora/RHEL (`lib64`, `lib`), preservando `daemon-frame-capture/install.sh` e a extensão Flatpak intactos.
- O DevContainer (`.devcontainer/Dockerfile`) hoje possui `gcc-multilib`, mas não `g++-multilib` nem `nfpm`.

## Goals / Non-Goals

**Goals:**
- Estruturar receitas `nfpm` únicas por componente (`daemon/packaging/nfpm/` e `daemon-frame-capture/packaging/nfpm/`) gerando `.deb` e `.rpm` em `dist/`.
- Isolar o código Python sob `montrics_daemon.*`, mantendo compatibilidade total com `poetry -C daemon run ...`, `scripts/test_sender.py` e `pytest`.
- Garantir resolução de `layout.yml` com expansão de `~` e busca em `~/.config/Montrics/`, além de orientação acionável no log e na documentação.
- Integrar `systemd --user` e regra `udev` `TAG+="uaccess"` compatível com `73-seat-late.rules`.
- Garantir mapeamento único sob `/usr/lib/montrics-capture/` compatível com `$LIB` em Debian e Fedora sem duplicar binários.

**Non-Goals:**
- Suporte a empacotamento ARM/aarch64 (apenas `all`/`noarch` para o daemon e `amd64`/`x86_64` para frame-capture).
- Instalação system-wide de `scripts/` de desenvolvimento (`preview_layout.py`, `test_sender.py`, `export_lvgl_icon.py`).
- Publicação em repositórios de distro, assinatura GPG ou pipelines CI.

## Decisions

### 1. Receitas unificadas `nfpm` por componente (`daemon/packaging/nfpm/` e `daemon-frame-capture/packaging/nfpm/`)
- **Decisão:** Criar `daemon/packaging/nfpm/montrics-daemon.yaml` e `daemon-frame-capture/packaging/nfpm/montrics-frame-capture.yaml` consumindo `${VERSION}` (default `0.1.0` passado pelo `Makefile`, já que `nfpm` não expande `${VERSION:-0.1.0}`) e usando `overrides.deb` e `overrides.rpm` para diferenças de nomes de pacotes (`arch: "all"` no topo mapeia automaticamente para `noarch` no `.rpm`, sem `overrides.rpm.arch`, e `contents` usa globs `*.py` por diretório em vez de `type: tree`/`exclude`, que não é suportado no `nfpm` 2.41.1).
- **Mapeamento de dependências de `montrics-daemon`:**
  - `overrides.deb.depends`: `python3 (>= 3.10)`, `python3-psutil`, `python3-serial`, `python3-yaml`, `python3-msgpack`, `python3-pil`.
  - `overrides.rpm.depends`: `python3 >= 3.10`, `python3-psutil`, `python3-pyserial`, `python3-pyyaml`, `python3-msgpack`, `python3-pillow`.
- **Mapeamento de dependências de `montrics-daemon-frame-capture`:**
  - `overrides.deb.depends`: `libc6`, `libstdc++6`, `libgcc-s1`; `overrides.deb.recommends`: `libc6:i386`, `libstdc++6:i386`, `libgcc-s1:i386`.
  - `overrides.rpm.depends`: `glibc`, `libstdc++`, `libgcc`; `overrides.rpm.recommends`: `glibc(x86-32)`, `libstdc++(x86-32)`, `libgcc(x86-32)`.
  - **Motivo do `recommends` para 32-bit:** Exigir `:i386` em `depends` bloquearia instalação em Debian/Ubuntu sem `dpkg --add-architecture i386` habilitado; hosts que rodam jogos 32-bit/Steam já possuem multilib instalado.
- **Alternativa considerada:** Manter diretórios `debian/` e `.spec` separados. Rejeitada pela duplicação de arquivos, regras de instalação e risco de divergência entre Debian e Fedora.

### 2. Namespace `montrics_daemon` e instalação em `/usr/lib/montrics-daemon/`
- **Decisão:** Mover `config/`, `device/`, `hardware_monitor/` e o módulo principal `daemon.py` para `daemon/montrics_daemon/`, adicionando `daemon/montrics_daemon/__init__.py` e `daemon/montrics_daemon/__main__.py`.
  - Atualizar `daemon/pyproject.toml` para `packages = [{ include = "montrics_daemon" }]` e `[project.scripts] montrics-daemon = "montrics_daemon.daemon:main"`.
  - Manter `daemon/daemon.py` como wrapper fino que delega para `montrics_daemon.daemon.main()`, preservando `poetry -C daemon run python daemon.py` e `make daemon-run`.
  - Atualizar imports e alvos de `unittest.mock.patch` em `daemon/tests/` e em `scripts/test_sender.py`.
  - No pacote `montrics-daemon`, copiar `daemon/montrics_daemon/` para `/usr/lib/montrics-daemon/montrics_daemon/` e instalar o script entrypoint `daemon/packaging/nfpm/montrics-daemon` (`#!/usr/bin/python3`) em `/usr/bin/montrics-daemon`, garantindo `/usr/lib/montrics-daemon` no `sys.path` antes de importar `montrics_daemon.daemon`.
- **Alternativa considerada:** Instalar em `/usr/lib/python3/dist-packages/` (específico do Debian, inexistente no Fedora) ou `/usr/lib/python3.12/site-packages/` (quebra em atualização de versão minor do Python). Rejeitada por portabilidade entre distros e versões de Python.

### 3. Expansão de `~` e resolução contra `~/.config/Montrics/` em `SerialDevice`
- **Decisão:** Em `SerialDevice.get_layout_payload()` (`daemon/montrics_daemon/device/serial_device.py`):
  1. Obter `layout_path = self.config.device.layout_file or "device-layout/default_320x240/layout.yml"`.
  2. Expandir usuário com `expanded_path = os.path.expanduser(layout_path)`.
  3. Se `os.path.isabs(expanded_path)`, verificar apenas `[expanded_path]`.
  4. Caso contrário (caminho relativo), construir lista ordenada sem duplicatas:
     - `expanded_path` (CWD);
     - `os.path.join(os.path.expanduser("~/.config/Montrics"), expanded_path)` (diretório de configuração do usuário);
     - relativo a `daemon/` (`os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))`);
     - relativo à raiz do repositório (`os.path.dirname(daemon_dir)`).
  5. Preservar intacta a proibição de fallback/reescrita de `layouts/...` para `device-layout/...`.
  6. Quando nenhum candidato for arquivo válido, registrar `logger.error` indicando os caminhos consultados e instruindo explicitamente o usuário a baixar/copiar um diretório de layout (ex.: `device-layout/default_320x240` do repositório) para `~/.config/Montrics/` ou outra pasta e apontar `device.layout_file` em `~/.config/Montrics/config.yml`.
- **Nota sobre layout padrão:** `DeviceConfig.layout_file` permanece `"device-layout/default_320x240/layout.yml"` para não quebrar testes e specs existentes de `daemon-config` (`Caminho padrão de layout_file sem fallback legado`). Se o usuário copiar `device-layout/` inteiro para `~/.config/Montrics/device-layout/`, o valor padrão funciona diretamente; se copiar para outra pasta ou usar outro nome, configura `device.layout_file` (suportando `~`, relativo a `~/.config/Montrics/`, ou caminho absoluto/rede montado).

### 4. Integração `systemd --user` e regra `udev` `70-montrics-serial.rules`
- **Decisão:**
  - `daemon/packaging/nfpm/montrics-daemon.service` → `/usr/lib/systemd/user/montrics-daemon.service`:
    - `[Unit]` com descrição e documentação básica.
    - `[Service]` com `ExecStart=/usr/bin/montrics-daemon`, `Restart=on-failure`, `RestartSec=3`.
    - `[Install]` com `WantedBy=default.target`.
  - `daemon/packaging/nfpm/70-montrics-serial.rules` → `/usr/lib/udev/rules.d/70-montrics-serial.rules`:
    - Cinco regras `ACTION=="add|change", SUBSYSTEM=="tty", ATTRS{idVendor}=="...", ATTRS{idProduct}=="...", TAG+="uaccess"` (ou `SUBSYSTEM=="tty", ATTRS{idVendor}=="...", ATTRS{idProduct}=="...", TAG+="uaccess"`) para:
      - `1a86:7523` (WCH CH340/CH341)
      - `1a86:55d4` (WCH CH9102)
      - `1a86:55d3` (WCH CH343)
      - `10c4:ea60` (Silicon Labs CP210x)
      - `303a:1001` (Espressif USB Serial/JTAG)
    - Numeração `70-` garante avaliação antes da regra padrão `73-seat-late.rules` do `systemd-udevd` que aplica a ACL de sessão para `TAG+="uaccess"`.
  - Script `postinstall` em `daemon/packaging/nfpm/postinstall.sh`: se `/run/udev/control` existir e `udevadm` estiver disponível, executa `udevadm control --reload-rules >/dev/null 2>&1 || true` e `udevadm trigger --subsystem-match=tty >/dev/null 2>&1 || true`.

### 5. Layout híbrido `$LIB` para `montrics-daemon-frame-capture` (Debian + Fedora)
- **Decisão:**
  - Wrapper de sistema `daemon-frame-capture/packaging/nfpm/montrics-capture-gl` → `/usr/bin/montrics-capture-gl` definindo:
    `SHIM='/usr/lib/montrics-capture/$LIB/libmontrics_capture_shim.so'`
    mantendo exatamente a mesma lógica `case ":${LD_PRELOAD:-}:"` + `export MONTRICS_CAPTURE_GL_ENABLE=1` + `exec "$@"` do wrapper local/Flatpak.
  - Arquivos reais sob `/usr/lib/montrics-capture/`:
    - `/usr/lib/montrics-capture/lib/x86_64-linux-gnu/libmontrics_capture_{shim,gl,vk}.so` (64-bit)
    - `/usr/lib/montrics-capture/lib/i386-linux-gnu/libmontrics_capture_{shim,gl,vk}.so` (32-bit, renomeados sem sufixo `_32`)
  - Symlinks relativos empacotados via `nfpm`:
    - `/usr/lib/montrics-capture/lib64` → `lib/x86_64-linux-gnu`
    - `/usr/lib/montrics-capture/lib/libmontrics_capture_shim.so` → `i386-linux-gnu/libmontrics_capture_shim.so`
    - `/usr/lib/montrics-capture/lib/libmontrics_capture_gl.so` → `i386-linux-gnu/libmontrics_capture_gl.so`
    - `/usr/lib/montrics-capture/lib/libmontrics_capture_vk.so` → `i386-linux-gnu/libmontrics_capture_vk.so`
  - **Verificação com `shim.c`:** Em `daemon-frame-capture/src/gl/shim.c`, `load_adjacent_opengl_lib()` chama `realpath(map->l_name, NULL)`. Mesmo quando carregado via symlink no Fedora (`/usr/lib/montrics-capture/lib64/libmontrics_capture_shim.so` ou `/usr/lib/montrics-capture/lib/libmontrics_capture_shim.so`), `realpath` resolve para o diretório real `x86_64-linux-gnu/` ou `i386-linux-gnu/` e carrega o `libmontrics_capture_gl.so` correspondente; adicionalmente, os symlinks em `lib/` também tornam `libmontrics_capture_gl.so` adjacente sem `realpath`.
  - Manifestos Vulkan de sistema `daemon-frame-capture/packaging/nfpm/montrics_capture.json` e `montrics_capture_32.json` → `/usr/share/vulkan/implicit_layer.d/`, usando `library_path` absoluto (`/usr/lib/montrics-capture/lib/x86_64-linux-gnu/libmontrics_capture_vk.so` e `/usr/lib/montrics-capture/lib/i386-linux-gnu/libmontrics_capture_vk.so`).
  - `daemon-frame-capture/install.sh`, `daemon-frame-capture/montrics-capture-gl` e `daemon-frame-capture/montrics_capture*.json` permanecem intocados; os arquivos da extensão Flatpak (`org.freedesktop.Platform.VulkanLayer.MontricsCapture.yml`, `montrics-capture-gl-extension`, `montrics_capture_extension*.json`) são movidos de `daemon-frame-capture/flatpak/` para `daemon-frame-capture/packaging/flatpak/` mantendo comportamento idêntico, ajustando `sources[0].path` para `../..` no manifest Flatpak, `EXTENSION_WRAPPER`/`EXTENSION_LAYER_JSON*` em `daemon-frame-capture/Makefile`, `frame-capture-flatpak-build` no `Makefile` raiz e a referência em `daemon-frame-capture/ACCEPTANCE.md`.

### 6. DevContainer (`nfpm` + `g++-multilib`) e alvos `Makefile`
- **Decisão:**
  - `.devcontainer/Dockerfile`: adicionar `g++-multilib` ao `apt-get install` (corrige compilação de `libmontrics_capture_gl_32.so` e `libmontrics_capture_vk_32.so` dentro do container) e instalar `nfpm` em `/usr/local/bin/nfpm` a partir de release oficial pinada do GitHub (`v2.41.1`, mapeando `amd64` → `x86_64` para o tarball `Linux_${NFPM_ARCH}.tar.gz`).
  - `Makefile`: adicionar `VERSION ?= 0.1.0`, `DIST_DIR ?= dist`, e alvos:
    - `package-daemon`: gera `.deb` e `.rpm` de `montrics-daemon` em `$(DIST_DIR)`.
    - `package-frame-capture`: depende de `frame-capture-build` e gera `.deb` e `.rpm` de `montrics-daemon-frame-capture` em `$(DIST_DIR)`.
    - `package`: executa `package-daemon` e `package-frame-capture`.
  - `.gitignore`: adicionar `dist/` (e eventuais artefatos de staging se não ficarem em `/tmp` ou `dist/.stage`).

## Risks / Trade-offs

- **[Builds C++ 32-bit dependem de headers/libs multilib]** → Adicionar `g++-multilib` ao `.devcontainer/Dockerfile` e fazer `package-frame-capture` exigir as 6 bibliotecas (`.so` 64 e 32 bits) via `frame-capture-build` antes de invocar `nfpm`, falhando explicitamente se algum artefato 32-bit estiver ausente em build fora do container.
- **[Refatoração de imports em `daemon/` pode quebrar testes com `mock.patch`]** → Atualizar todos os testes e `scripts/test_sender.py` em uma task dedicada antes das tasks que dependem do novo namespace e rodar `poetry -C daemon run pytest tests` como gate imediato.
- **[Instalação em Debian/Ubuntu sem multiarch `i386` habilitado]** → Declarar pacotes `:i386` em `recommends` em vez de `depends`, evitando quebra do `apt install` em hosts exclusivamente 64-bit.
- **[Reload de `udev` durante instalação em container/chroot]** → Script `postinstall` protege `udevadm` com teste de `/run/udev/control` e `|| true`.
