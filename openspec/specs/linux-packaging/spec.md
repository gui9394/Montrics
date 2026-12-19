# linux-packaging Specification

## Purpose

Empacotamento distribuível do daemon Montrics e da camada de captura de quadros em formatos `.deb` e `.rpm` via receitas unificadas `nfpm`, integrando unit `systemd --user`, regras `udev` e automação de build via `Makefile` e DevContainer.

## Requirements

### Requirement: Empacotamento unificado de montrics-daemon e montrics-daemon-frame-capture via nfpm

O projeto SHALL fornecer receitas YAML unificadas para `nfpm` e alvos no `Makefile` capazes de gerar pacotes `.deb` e `.rpm` distintos para `montrics-daemon` (`all`/`noarch`) e `montrics-daemon-frame-capture` (`amd64`/`x86_64`), com suporte no DevContainer.

#### Scenario: Geração dos pacotes do daemon em ambos os formatos
- **WHEN** o empacotamento de `montrics-daemon` é executado via `Makefile` ou `nfpm`
- **THEN** são gerados os arquivos `.deb` (`all`) e `.rpm` (`noarch`) contendo o código sob `montrics_daemon`, `/usr/bin/montrics-daemon`, a unit `systemd --user` e a regra `udev`

#### Scenario: Geração dos pacotes da camada de captura em ambos os formatos
- **WHEN** o empacotamento de `montrics-daemon-frame-capture` é executado após o build de 64 e 32 bits
- **THEN** são gerados os arquivos `.deb` (`amd64`) e `.rpm` (`x86_64`) contendo wrapper, manifestos Vulkan e bibliotecas 64/32-bit

#### Scenario: Ferramentas disponíveis no DevContainer
- **WHEN** a imagem do DevContainer é construída a partir de `.devcontainer/Dockerfile`
- **THEN** o ambiente disponibiliza `nfpm` e a toolchain multilib C/C++ completa (`gcc-multilib`, `g++-multilib`) para compilar e empacotar ambos os componentes

### Requirement: Runtime com Python do sistema e namespace montrics_daemon

O pacote `montrics-daemon` SHALL instalar o código Python sob o namespace `montrics_daemon` em `/usr/lib/montrics-daemon/` (independente da versão minor do Python) com entrypoint `/usr/bin/montrics-daemon` usando `#!/usr/bin/python3`, preservando a execução de desenvolvimento via `poetry -C daemon run` e a suíte `pytest`.

#### Scenario: Execução pelo entrypoint instalado sem virtualenv
- **WHEN** `/usr/bin/montrics-daemon` é invocado com o Python do sistema sem virtualenv ativo
- **THEN** o entrypoint garante `/usr/lib/montrics-daemon` no `sys.path` e inicia `montrics_daemon` sem erros de importação

#### Scenario: Preservação do fluxo de desenvolvimento e testes
- **WHEN** `poetry -C daemon run pytest tests`, `poetry -C daemon run python daemon.py` ou `scripts/test_sender.py` são executados no repositório
- **THEN** todos os imports resolvem `montrics_daemon.*` corretamente e os testes passam

### Requirement: Dependências nativas por distribuição no montrics-daemon

As receitas de `montrics-daemon` SHALL declarar as dependências Python nativas equivalentes em cada família de distribuição: `python3-psutil`, `python3-serial`, `python3-yaml`, `python3-msgpack` e `python3-pil` para `.deb`, e `python3-psutil`, `python3-pyserial`, `python3-pyyaml`, `python3-msgpack` e `python3-pillow` para `.rpm`.

#### Scenario: Metadados de dependência no pacote Debian
- **WHEN** os metadados `Depends` do `.deb` gerado de `montrics-daemon` são inspecionados
- **THEN** constam `python3`, `python3-psutil`, `python3-serial`, `python3-yaml`, `python3-msgpack` e `python3-pil`

#### Scenario: Metadados de dependência no pacote RPM
- **WHEN** os metadados `Requires` do `.rpm` gerado de `montrics-daemon` são inspecionados
- **THEN** constam `python3`, `python3-psutil`, `python3-pyserial`, `python3-pyyaml`, `python3-msgpack` e `python3-pillow`

### Requirement: Ausência de device-layout embutido nos pacotes

Nenhum pacote `.deb` ou `.rpm` gerado SHALL incluir os arquivos de `device-layout/`, e a documentação do projeto SHALL orientar como obter layouts e configurá-los em `~/.config/Montrics/` ou em qualquer diretório local ou de rede.

#### Scenario: Conteúdo do pacote montrics-daemon sem layouts embutidos
- **WHEN** a lista de arquivos do `.deb` e do `.rpm` de `montrics-daemon` é inspecionada
- **THEN** não há arquivos de `device-layout/` nem `layout.yml` empacotados

#### Scenario: Documentação de obtenção de layouts após instalação por pacote
- **WHEN** o usuário consulta `README.md` ou a documentação de arquitetura após instalar o pacote
- **THEN** encontra instruções claras para baixar ou copiar um layout para `~/.config/Montrics/` (ou outro caminho) e configurá-lo via `device.layout_file`

### Requirement: Serviço systemd de usuário para o daemon

O pacote `montrics-daemon` SHALL instalar o arquivo de unidade `/usr/lib/systemd/user/montrics-daemon.service` configurando `/usr/bin/montrics-daemon` para execução sob a sessão do usuário, alinhado com `~/.config/Montrics/config.yml`.

#### Scenario: Habilitação e execução via systemd --user
- **WHEN** `/usr/lib/systemd/user/montrics-daemon.service` é inspecionado após a instalação do pacote
- **THEN** a unit define `ExecStart=/usr/bin/montrics-daemon`, reinício em falha e instalação sob `default.target` na sessão do usuário

### Requirement: Regra udev uaccess para chips seriais ESP32 e CYD

O pacote `montrics-daemon` SHALL instalar `/usr/lib/udev/rules.d/70-montrics-serial.rules` atribuindo `TAG+="uaccess"` aos dispositivos `tty` com VID:PID `1a86:7523`, `1a86:55d4`, `1a86:55d3`, `10c4:ea60` e `303a:1001`.

#### Scenario: Permissões de acesso sem grupo dialout
- **WHEN** `/usr/lib/udev/rules.d/70-montrics-serial.rules` é inspecionado
- **THEN** contém regras `SUBSYSTEM=="tty"` com `TAG+="uaccess"` para CH340/CH341 (`1a86:7523`), CH9102 (`1a86:55d4`), CH343 (`1a86:55d3`), CP210x (`10c4:ea60`) e Espressif USB Serial/JTAG (`303a:1001`)
