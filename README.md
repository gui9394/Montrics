# Montrics - Monitor de Hardware & Telemetria em Tempo Real

O **Montrics** é um sistema completo e de alto desempenho para monitoramento de hardware de PC com exibição de telemetria em tempo real em displays externos dedicados (como a placa ESP32-2432S028, popularmente conhecida como "Cheap Yellow Display" / CYD).

O ecossistema coleta métricas de **CPU, GPU, RAM, VRAM** e dados de desempenho de jogos em microssegundos (**FPS, FPS Mínimo 1% Low, Frametime e Frame Generation**) através da captura nativa de quadros do [`daemon-frame-capture/`](daemon-frame-capture/README.md) — que emite um evento por quadro apresentado (Vulkan e OpenGL), com as métricas calculadas pelo daemon — exibindo tudo em interfaces visuais modernas renderizadas via **LVGL 8**.

---

## Destaques do Projeto

- **Motor de Layout Dinâmico (*Dynamic Layout Engine*):** As telas são definidas de forma declarativa em arquivos YAML (`layout.yml`). É possível alterar temas, cores, posições, fontes e métricas sem precisar alterar código C++ ou regravar o firmware do display.
- **Suporte a Frame Generation & Métricas de Quadros:** Captura em ultra-baixa latência via [`daemon-frame-capture/`](daemon-frame-capture/README.md), que intercepta presents Vulkan e trocas de buffer OpenGL (GLX/EGL) e emite um evento por quadro; o daemon calcula FPS, 1% Low e frametimes, diferenciando FPS nativo da engine (`fps_app`) do FPS interpolado de saída (`fps_out`).
- **Pipeline Automatizado de Assets Gráficos:** Conversor em Python embutido no serviço que carrega ícones locais (PNG, WEBP, etc.) e os converte dinamicamente para buffers de imagem nativos do LVGL 8 (máscaras alfa suavizadas de 8-bit com suporte a recolorização dinâmica ou imagens coloridas).
- **Expressões Lógicas e Visibilidade Condicional:** Suporte no firmware a operadores lógicos (`!`, `>`, `<`, `>=`, `<=`) para exibir, ocultar ou modular widgets e séries de gráficos em tempo real (ex.: exibir indicadores de Frame Generation apenas quando a tecnologia estiver ativa).
- **Comunicação Binária de Alto Desempenho:** Protocolo serial rápido e compacto serializado em **MessagePack** com enquadramento binário resiliente (`0xAA 0x55`).
- **Suporte Dinâmico à Rotação da Tela:** Suporte a 4 orientações físicas (`landscape`, `landscape_inverted`, `portrait`, `portrait_inverted`) com rotação por hardware no display ILI9341 (zero custo de CPU), hot-reload imediato sem reiniciar a placa e persistência em memória Flash NVS.
- **Flexibilidade Total de Layouts:** Layouts customizados podem residir em qualquer pasta do sistema de arquivos, bastando apontar o caminho do arquivo `layout.yml`.

---

## Visão Geral da Arquitetura

O projeto conecta o ambiente do PC Host ao microcontrolador embarcado em um fluxo contínuo e desacoplado:

```mermaid
flowchart LR
    subgraph PC_Host["PC Host (Linux / Windows)"]
        Sensors["Sensores do Sistema<br/>(CPU, GPU, RAM)"]
        VK["daemon-frame-capture<br/>(quadros Vulkan/OpenGL)"]
        Service["Montrics Daemon<br/>(daemon)"]
        Sensors --> Service
        VK --> Service
    end

    subgraph Serial_Comm["Comunicação Serial"]
        MsgPack["MessagePack Framing<br/>(460800 bps via USB)"]
    end

    subgraph Display_Unit["Display Embarcado (ESP32)"]
        FW["Firmware Montrics<br/>(TFT_eSPI + ArduinoJson)"]
        UI["LVGL 8 Graphics<br/>(Dynamic UI Engine)"]
        FW --> UI
    end

    Service -->|0xAA 0x55 + MessagePack| MsgPack
    MsgPack --> FW
```

### Componentes Principais

1. **Firmware Embarcado ([`device-firmware/ESP32-2432S028`](device-firmware/ESP32-2432S028)):**
   Firmware desenvolvido em C++ com PlatformIO, TFT_eSPI e LVGL 8. Responsável por responder ao handshake de busca, instanciar dinamicamente os widgets do layout e manter o display atualizado sem bloqueios.
2. **Serviço Host Daemon ([`daemon`](daemon)):**
   Aplicativo em segundo plano em Python gerenciado via Poetry. Responsável pela conexão na porta serial configurada em `~/.config/Montrics/config.yml` (`device.serial_port`), coleta contínua dos sensores de hardware e envio periódico dos pacotes.
   > [!NOTE]
   > Os detalhes da arquitetura interna e implementação dos módulos do serviço serão disponibilizados em documentação específica dedicada.
3. **Captura de Quadros ([`daemon-frame-capture/`](daemon-frame-capture/README.md)):**
   Camada nativa de baixíssima sobrecarga que intercepta presents Vulkan e trocas de buffer OpenGL (GLX/EGL) de jogos e aplicações 3D nativas ou via Proton/Steam e emite um evento por quadro apresentado ao daemon, que calcula FPS, frametime, 1% Low e Frame Generation. Consulte [`daemon-frame-capture/README.md`](daemon-frame-capture/README.md) para o contrato do datagrama, as variáveis de ambiente e os diretórios de instalação.
4. **Motor de Layouts ([`device-layout`](device-layout) e [`docs/layout.md`](docs/layout.md)):**
   Definições em YAML e assets visuais que determinam como as informações são dispostas no display.
5. **Scripts e Ferramentas ([`scripts`](scripts)):**
   Utilitários de teste, simulação de telemetria e ferramentas auxiliares de conversão gráfica.

---

## Protocolo de Comunicação Serial

A comunicação serial opera por padrão a **460800 bps** (com suporte e fallback para 115200 bps) e utiliza um enquadramento binário simples e confiável:

```
[0xAA] [0x55] [Length (2 bytes uint16 big-endian)] [Payload MessagePack]
```

### Fluxo de Conexão e Handshake

```mermaid
sequenceDiagram
    participant Host as PC Host (Service)
    participant Dev as Display (ESP32)

    Note over Host,Dev: 1. Fase de Descoberta
    Host->>Dev: {"type": "device_search", "device": "Montrics"}
    Dev-->>Host: {"type": "device_info", "protocol": "2.1", "screen": {"rotation": "landscape", "width": 320, "height": 240}, ...}

    Note over Host,Dev: 2. Configuração Dinâmica (Opcional - Rotação / NVS)
    opt Configuração de Tela
        Host->>Dev: {"type": "config", "screen": {"rotation": "landscape_inverted"}, "save": true}
        Dev-->>Host: {"type": "config_ack", "status": "ok", "screen": {"rotation": "landscape_inverted", "width": 320, "height": 240}}
    end

    Note over Host,Dev: 3. Envio do Layout Dinâmico
    Host->>Dev: {"type": "layout_config", "screen": {...}, "widgets": [...]}
    Dev-->>Host: {"type": "layout_ack", "status": "ok", "widgets_count": 28, ...}

    Note over Host,Dev: 4. Telemetria Contínua (ex: a cada 500ms)
    loop Telemetria Periódica
        Host->>Dev: {"type": "data", "cpu_use": 45, "gpu_temp": 58, "fps_out": 120, ...}
        Dev->>Dev: Atualiza labels, gráficos e visibilidade
    end
```

---

## Primeiros Passos

### Instalação em Linux por pacotes

Os pacotes oficiais do daemon e da captura de quadros estão disponíveis separadamente:

- `montrics-daemon` (`.deb` / `.rpm`) instala o executável `/usr/bin/montrics-daemon`, o módulo Python em `/usr/lib/montrics-daemon/montrics_daemon/` e o serviço de usuário `montrics-daemon.service`.
- `montrics-daemon-frame-capture` (`.deb` / `.rpm`) instala o wrapper `/usr/bin/montrics-capture-gl`, as bibliotecas nativas e as camadas Vulkan em `/usr/share/vulkan/implicit_layer.d/`.

Os pacotes podem ser gerados a partir do repositório:

```bash
make package-daemon            # Gera .deb e .rpm de montrics-daemon em dist/
make package-frame-capture     # Gera .deb e .rpm de montrics-daemon-frame-capture em dist/
make package                   # Gera ambos os pacotes
```

Instale os pacotes gerados conforme a distribuição:

```bash
# Debian/Ubuntu
sudo apt install ./dist/montrics-daemon_*.deb
sudo apt install ./dist/montrics-daemon-frame-capture_*.deb

# Fedora/RHEL
sudo dnf install ./dist/montrics-daemon-*.rpm
sudo dnf install ./dist/montrics-daemon-frame-capture-*.rpm
```

As definições nfpm usadas pelo empacotamento ficam em `daemon/packaging/nfpm/` e `daemon-frame-capture/packaging/nfpm/`; a extensão Flatpak da captura fica em `daemon-frame-capture/packaging/flatpak/`.

Depois de instalar `montrics-daemon`, habilite o daemon por usuário:

```bash
systemctl --user enable --now montrics-daemon
```

O pacote instala a regra udev `/usr/lib/udev/rules.d/70-montrics-serial.rules`, com `TAG+="uaccess"` para CH340/CH341, CH9102, CH343, CP210x e Espressif USB Serial/JTAG. Isso concede acesso à sessão local sem exigir o grupo `dialout`.

Nenhum layout de `device-layout/` é embutido nos pacotes: as personalizações devem permanecer sob controle do usuário e não podem ser sobrescritas por uma atualização. Baixe ou copie o layout desejado do repositório para `~/.config/Montrics/`, por exemplo:

```text
~/.config/Montrics/device-layout/default_320x240/layout.yml
~/.config/Montrics/meu_layout/layout.yml
```

Também é possível usar uma pasta local ou um diretório de rede montado. Aponte o arquivo em `~/.config/Montrics/config.yml`:

```yaml
device:
  layout_file: "~/.config/Montrics/meu_layout/layout.yml"
  # Caminhos relativos são resolvidos a partir de ~/.config/Montrics/
  # layout_file: "device-layout/default_320x240/layout.yml"
  # layout_file: "/caminho/local/ou/montado/meu_layout/layout.yml"
```

O campo `device.layout_file` aceita `~`, caminhos relativos a `~/.config/Montrics/` e caminhos absolutos.

O pacote `montrics-daemon-frame-capture` pode ser ativado em jogos Vulkan e OpenGL já com os arquivos instalados no sistema:

```text
MONTRICS_CAPTURE_ENABLE=1 %command%
montrics-capture-gl %command%
```

Para uma instalação local de desenvolvimento, continue usando `./daemon-frame-capture/install.sh`; a extensão Flatpak pode ser construída separadamente com `make frame-capture-flatpak-build`.

### Fluxo Unificado via `Makefile` (Dentro/Fora do Container, Podman e Docker)

O repositório inclui um [`Makefile`](Makefile) na raiz que detecta automaticamente se você está no host ou dentro do DevContainer Montrics e suporta **Podman** (padrão quando disponível, com flags rootless/SELinux) ou **Docker**:

```bash
make help                              # Lista todos os alvos e variáveis
make dev-image-build                   # Constrói a imagem do DevContainer
make dev-shell                         # Abre shell interativo no DevContainer
make daemon-sync                       # Sincroniza dependências Python (Poetry)
make daemon-tests                      # Executa a suíte de testes Python (pytest)
make daemon-run                        # Inicia o daemon mapeando rede, serial e ~/.config/Montrics
make daemon-run-mock                   # Envia telemetria simulada para a placa (test_sender.py)
make device-firmware-esp32-2432s028-build     # Compila o firmware ESP32 via PlatformIO
make device-firmware-esp32-2432s028-flash     # Grava o firmware no ESP32 via USB serial
make frame-capture-build             # Compila a daemon-frame-capture (64 e 32 bits)
make frame-capture-flatpak-build       # Constrói a extensão Flatpak da daemon-frame-capture para o Steam Flatpak
make build                             # Compila daemon-frame-capture e firmware ESP32
make device-layout-preview             # Gera prévia PNG na pasta de $(LAYOUT)
make device-layout-preview-all         # Gera prévias PNG dentro de todos os layouts
make spec-validate                     # Valida specs e changes com OpenSpec
make check                             # Executa daemon-tests + build + spec-validate
```

Variáveis sobrescrevíveis na linha de comando:
- `CONTAINER_CLI=docker` ou `podman` (auto-detectado por padrão)
- `USE_CONTAINER=auto|1|0` (`0` força execução nativa no host)
- `SERIAL_PORT=/dev/ttyUSB0` (padrão detecta `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` ou fallback)
- `LAYOUT=device-layout/grid_6_320x240/layout.yml` (layout usado em `make device-layout-preview` e `make daemon-run-mock`)

### Execução no Windows

O firmware, o protocolo serial e o daemon rodam no Windows. A captura de quadros `daemon-frame-capture` (GLX/EGL/Vulkan, Flatpak) continua só no Linux; no Windows o FPS vem do [PresentMon 2](https://github.com/GameTechDev/PresentMon/releases). Os alvos do `Makefile` são do fluxo Linux: no Windows use os comandos abaixo, em PowerShell, a partir da raiz do repositório.

#### 1. Preparar (uma vez)

Requer Python 3.10 ou mais novo.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .\daemon pytest
```

Para o FPS, baixe o executável de console do PresentMon 2 e salve como `%LOCALAPPDATA%\Montrics\PresentMon\PresentMon.exe`. Para a temperatura, o clock e o nome de uma GPU NVIDIA basta o driver instalado.

#### 2. Ver a tela no terminal, sem a placa

```powershell
.\.venv\Scripts\python.exe -m montrics_daemon.preview
```

O console redesenha CPU, RAM, GPU e FPS com o mesmo `config.yml` do daemon, sem abrir a serial. `--once` imprime uma amostra e sai. `Ctrl+C` encerra.

O FPS só aparece se o PresentMon puder abrir uma sessão de rastreio, o que pede administrador. Há três formas:

- **Um terminal:** abra o PowerShell como administrador e rode o comando acima. O console inicia a captura sozinho.
- **Dois terminais:** deixe o console num terminal comum e rode a captura, com a saída visível, num terminal de administrador:

  ```powershell
  .\.venv\Scripts\python.exe -m montrics_daemon.frame_bridge --presentmon "$env:LOCALAPPDATA\Montrics\PresentMon\PresentMon.exe" --stop-existing
  ```

- **Sem administrador:** adicione seu usuário ao grupo Usuários de Log de Desempenho (uma vez, como administrador) e entre de novo no Windows.

  ```powershell
  Add-LocalGroupMember -SID S-1-5-32-559 -Member $env:USERNAME
  ```

A captura escreve uma linha por segundo, enquanto algo desenha na tela:

```text
15:57:01 foco=jogo.exe | origem=jogo.exe pid=4084 138 q/s (em foco) | outros: orca.exe 46
```

O FPS mostrado é o do processo da janela em foco. Se ele não apresentar ao menos 4 quadros por segundo, é o do processo com mais FPS. `dwm.exe` e o shell ficam de fora. Para fixar um jogo, defina `$env:MONTRICS_FRAME_PROCESS = "jogo.exe"` antes de iniciar a captura. `MONTRICS_PRESENTMON` aponta um executável em outro lugar.

No Git Bash os mesmos comandos usam barras normais: `./.venv/Scripts/python.exe -m montrics_daemon.preview`.

#### 3. Com a placa CYD

O config fica em `%APPDATA%\Montrics\config.yml`, a menos que `MONTRICS_CONFIG` aponte outro arquivo. Ele é criado na primeira execução. Informe a porta COM da placa e, para NVIDIA, o índice NVML:

```yaml
device:
  serial_port: COM3
monitors:
  gpu:
    type: gpu
    gpu_id: "nvml:0"
  net:
    type: network
    interfaces:
      - Ethernet
```

```powershell
pio run -d device-firmware\ESP32-2432S028 -e esp32dev -t upload --upload-port COM3   # grava o firmware (PlatformIO)
.\.venv\Scripts\python.exe -m montrics_daemon                                        # inicia o daemon
```

O daemon não inicia a captura de FPS: rode o comando da captura (seção 2) em outro terminal de administrador. O daemon e o console usam a mesma porta UDP `9881`, então rode um de cada vez.

#### 4. Testes e simulação

```powershell
.\.venv\Scripts\python.exe -m pytest daemon\tests                                    # suíte do daemon
.\.venv\Scripts\python.exe scripts\test_sender.py --port COM3                        # dados simulados na placa
.\.venv\Scripts\python.exe scripts\preview_layout.py --device --scale 2              # PNG do layout
```

#### Se algo não aparecer

| Sintoma | Causa provável |
|---|---|
| `PresentMon precisa de administrador` | Abra o terminal como administrador ou entre no grupo de Log de Desempenho. |
| FPS parado em `0` com o PresentMon instalado | Sobrou uma sessão anterior. Rode a captura com `--stop-existing`. |
| Temperatura da CPU em `0` | A placa-mãe não expõe ACPI nem o contador PDH. O Montrics não instala driver de kernel. |
| `vram_shared` em `0` | Nenhum adaptador WDDM bate com a memória dedicada informada pela NVML. |

#### Detalhes por sistema

`nvml:0` é a primeira GPU NVIDIA. No Linux uma GTX também aceita o PCI `0000:01:00.0` (vendor `0x10de`) ou `nvml:0`, com o pacote Python `nvidia-ml-py` instalado; os pacotes `.deb`/`.rpm` não o declaram como dependência. Placa AMD no Linux continua no sysfs, com o PCI de sempre. No Windows, `vram_shared` sai do contador `GPU Adapter Memory\Shared Usage`.

`cpu.name` e `gpu.name` vêm da máquina, com até 20 caracteres para caber no layout 320x240. No Linux o nome da GPU AMD vem do sysfs ou da tabela `amdgpu.ids` do libdrm.

O workflow [`.github/workflows/ci.yml`](.github/workflows/ci.yml) roda a suíte do daemon no Ubuntu e no Windows a cada push e pull request. No Ubuntu ele também compila a `daemon-frame-capture` (64 e 32 bits) e o firmware ESP32. Não grava a placa e não lê a GPU física.

### Ambiente de Desenvolvimento Isolado (DevContainer + Podman Rootless)

Para manter o host livre de dependências de desenvolvimento (`gcc-multilib`, `libvulkan-dev`, Poetry e PlatformIO), o projeto inclui [`.devcontainer/devcontainer.json`](.devcontainer/devcontainer.json) e [`.devcontainer/Dockerfile`](.devcontainer/Dockerfile) pré-configurados para **Podman rootless** (`--userns=keep-id`, `--security-opt=label=disable`, `--group-add=keep-groups`):

```bash
# Dentro do DevContainer, você pode compilar e testar diretamente (ou via `make`):
make frame-capture-build                      # Compila a daemon-frame-capture (64 e 32 bits)
poetry -C daemon run pytest tests              # Executa a suíte de testes do daemon
pio run -d device-firmware/ESP32-2432S028      # Compila o firmware do ESP32
```

- **Upload USB Serial (`pio run -t upload`):** Para evitar falha ao iniciar o container quando a placa não estiver plugada, nenhum `--device` fica fixo por padrão. Quando for gravar no ESP32 dentro do container, conecte a placa e adicione `"--device=/dev/ttyUSB0"` em `runArgs` no [`.devcontainer/devcontainer.json`](.devcontainer/devcontainer.json) (ou faça o upload usando a porta mapeada).
- **Instalação da daemon-frame-capture no Host:** Após compilar com `make frame-capture-build`, instale no host com `./daemon-frame-capture/install.sh`; para o Steam Flatpak, use `make frame-capture-flatpak-build` e a extensão VulkanLayer (detalhes em [`daemon-frame-capture/README.md`](daemon-frame-capture/README.md)).

---

### 1. Gravação do Firmware no ESP32

O firmware é desenvolvido com o **PlatformIO**:

1. Abra a pasta `device-firmware/ESP32-2432S028` no VS Code com a extensão **PlatformIO IDE** instalada.
2. Conecte a placa ESP32-2432S028 à porta USB do computador.
3. Compile e envie o binário para a placa:
   ```bash
   cd device-firmware/ESP32-2432S028
   pio run -t upload
   ```
4. Ao inicializar, a tela de espera com o logotipo do Montrics será exibida até que o serviço do host estabeleça conexão.

---

### 2. Captura de Quadros — `daemon-frame-capture/` (Linux / Steam)

A captura de quadros vive em [`daemon-frame-capture/`](daemon-frame-capture/README.md): camada nativa que intercepta presents Vulkan e trocas de buffer OpenGL (GLX/EGL) e emite um evento (datagrama UDP) por quadro apresentado, sem overlay/HUD nem cálculo de métricas — FPS, frametime, 1% Low e Frame Generation são calculados pelo daemon. O contrato do datagrama, as variáveis de ambiente (`MONTRICS_CAPTURE_*`) e os diretórios de instalação estão documentados em [`daemon-frame-capture/README.md`](daemon-frame-capture/README.md).

```bash
make frame-capture-build          # Compila a daemon-frame-capture (64 e 32 bits)
make frame-capture-flatpak-build  # Constrói a extensão Flatpak para o Steam Flatpak
./daemon-frame-capture/install.sh # Instala a camada no host (64/32 bits)
```

- **Jogos Vulkan:** ative por jogo com `MONTRICS_CAPTURE_ENABLE=1 %command%` nas launch options do Steam (reinicie o Steam/launcher após defini-la).
- **Steam Flatpak:** instale a extensão construída por `make frame-capture-flatpak-build` (ver [`daemon-frame-capture/README.md`](daemon-frame-capture/README.md)); não copie arquivos para o prefixo do app.
- **Jogos OpenGL:** use o wrapper `montrics-capture-gl %command%` como launch option (caminho absoluto no Steam Flatpak, conforme o README da camada).

---

### 3. Execução do Serviço do PC Host

O serviço gerencia as dependências via **Poetry**:

```bash
cd daemon
poetry install
poetry run python daemon.py
```

O daemon lerá as configurações de `~/.config/Montrics/config.yml` (criando o arquivo padrão na primeira execução, onde você deve informar `device.serial_port`), realizará o handshake com o display Montrics, enviará o layout configurado, iniciará o envio das leituras de hardware e, quando a captura de quadros estiver ativa, calculará FPS, frametime e 1% Low a partir dos eventos de [`daemon-frame-capture/`](daemon-frame-capture/README.md).

---

### 4. Testes e Simulação sem Sensores Ativos

Para testar o display, validar novos layouts ou testar a rotação da tela sem precisar executar jogos ou depender de sensores específicos, utilize o script de simulação:

```bash
# Teste com layout padrão
poetry -C daemon run python ../scripts/test_sender.py --port /dev/ttyUSB0

# Teste configurando rotação de tela (landscape, landscape_inverted, portrait, portrait_inverted)
poetry -C daemon run python ../scripts/test_sender.py --rotation landscape_inverted

# Teste com layout customizado em qualquer pasta
poetry -C daemon run python ../scripts/test_sender.py --layout /caminho/para/meu_layout.yml
```

---

## Customização de Layouts

O Montrics permite a criação de telas totalmente personalizadas. Para consultar a especificação completa de sintaxe YAML, catálogo de widgets, fontes disponíveis, malha de alinhamento e sistema de condições, consulte a documentação dedicada:

👉 **[Guia Completo de Regras e Estrutura de Layout](docs/layout.md)**

---

## Estrutura do Repositório

```
Montrics/
├── docs/                      # Documentação técnica do projeto
│   └── layout.md              # Especificação completa do motor de layout
├── device-firmware/           # Firmware para displays embarcados
│   └── ESP32-2432S028/        # Projeto PlatformIO para Cheap Yellow Display (CYD)
├── device-layout/             # Layouts oficiais e nativos do projeto
│   └── default_320x240/       # Layout padrão horizontal de 320x240 pixels
├── scripts/                   # Utilitários de desenvolvimento e teste
│   ├── test_sender.py         # Simulador de telemetria e teste de layout via serial
│   └── export_lvgl_icon.py    # Utilitário para exportar e validar ícones LVGL
├── daemon/                    # Daemon em Python para o PC Host
│   ├── config/                # Gerenciamento de configurações do daemon
│   ├── device/                # Comunicação serial e conversor de imagens LVGL
│   └── hardware_monitor/      # Provedores de métricas de CPU, GPU e quadros
└── daemon-frame-capture/      # Captura nativa de quadros (Vulkan/OpenGL) para o daemon
```

---

## Licença

Projeto desenvolvido para monitoramento de hardware aberto, de alto desempenho e extensível. Consulte os arquivos individuais de cada módulo para mais informações sobre licenças e termos de uso.
