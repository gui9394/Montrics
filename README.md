# Montrics - Monitor de Hardware & Telemetria em Tempo Real

O **Montrics** é um sistema completo e de alto desempenho para monitoramento de hardware de PC com exibição de telemetria em tempo real em displays externos dedicados (como a placa ESP32-2432S028, popularmente conhecida como "Cheap Yellow Display" / CYD).

O ecossistema coleta métricas de **CPU, GPU, RAM, VRAM** e dados de desempenho de jogos em microssegundos (**FPS, FPS Mínimo 1% Low, Frametime e Frame Generation**) através de uma camada Vulkan nativa, exibindo tudo em interfaces visuais modernas renderizadas via **LVGL 8**.

---

## Destaques do Projeto

- **Motor de Layout Dinâmico (*Dynamic Layout Engine*):** As telas são definidas de forma declarativa em arquivos YAML (`layout.yml`). É possível alterar temas, cores, posições, fontes e métricas sem precisar alterar código C++ ou regravar o firmware do display.
- **Suporte a Frame Generation & Métricas Vulkan:** Captura de métricas em ultra-baixa latência via *Vulkan Implicit Layer*, diferenciando FPS nativo da engine (`fps_app`) do FPS interpolado de saída (`fps_out`), além de cálculo de 1% Low e frametimes.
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
        VK["Vulkan Layer<br/>(FPS, Frametime, FG)"]
        Service["Montrics Daemon<br/>(service)"]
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

1. **Firmware Embarcado ([`firmware/ESP32-2432S028`](firmware/ESP32-2432S028)):**
   Firmware desenvolvido em C++ com PlatformIO, TFT_eSPI e LVGL 8. Responsável por responder ao handshake de busca, instanciar dinamicamente os widgets do layout e manter o display atualizado sem bloqueios.
2. **Serviço Host Daemon ([`service`](service)):**
   Aplicativo em segundo plano em Python gerenciado via Poetry. Responsável pela conexão na porta serial configurada em `config.toml` (`device_serial_port`), coleta contínua dos sensores de hardware e envio periódico dos pacotes.
   > [!NOTE]
   > Os detalhes da arquitetura interna e implementação dos módulos do serviço serão disponibilizados em documentação específica dedicada.
3. **Vulkan Layer ([`vulkan_layer`](vulkan_layer)):**
   Camada implícita Vulkan de baixíssima sobrecarga compilada em C, capaz de interceptar jogos e aplicações 3D nativas ou via Proton/Steam para extrair métricas de apresentação e interpolação de quadros em tempo real.
4. **Motor de Layouts ([`layouts`](layouts) e [`docs/layout.md`](docs/layout.md)):**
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
make firmware-esp32-2432s028-build     # Compila o firmware ESP32 via PlatformIO
make firmware-esp32-2432s028-flash     # Grava o firmware no ESP32 via USB serial
make vulkan-layer-build                # Compila a Vulkan Layer (64 e 32 bits)
make vulkan-layer-install              # Compila (container) e instala Vulkan Layer no host
make build                             # Compila Vulkan Layer e firmware ESP32
make layout-preview                    # Gera prévia PNG na pasta de $(LAYOUT)
make layout-preview-all                # Gera prévias PNG dentro de todos os layouts
make spec-validate                     # Valida specs e changes com OpenSpec
make check                             # Executa daemon-tests + build + spec-validate
```

Variáveis sobrescrevíveis na linha de comando:
- `CONTAINER_CLI=docker` ou `podman` (auto-detectado por padrão)
- `USE_CONTAINER=auto|1|0` (`0` força execução nativa no host)
- `SERIAL_PORT=/dev/ttyUSB0` (padrão detecta `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` ou fallback)
- `LAYOUT=layouts/grid_6_320x240/layout.yml` (layout usado em `make layout-preview` e `make daemon-run-mock`)

### Ambiente de Desenvolvimento Isolado (DevContainer + Podman Rootless)

Para manter o host livre de dependências de desenvolvimento (`gcc-multilib`, `libvulkan-dev`, Poetry e PlatformIO), o projeto inclui [`.devcontainer/devcontainer.json`](.devcontainer/devcontainer.json) e [`.devcontainer/Dockerfile`](.devcontainer/Dockerfile) pré-configurados para **Podman rootless** (`--userns=keep-id`, `--security-opt=label=disable`, `--group-add=keep-groups`):

```bash
# Dentro do DevContainer, você pode compilar e testar diretamente (ou via `make`):
./vulkan_layer/install.sh --build-only          # Compila Vulkan Layer (64 e 32 bits)
poetry -C service run pytest tests              # Executa a suíte de testes do serviço
pio run -d firmware/ESP32-2432S028              # Compila o firmware do ESP32
```

- **Upload USB Serial (`pio run -t upload`):** Para evitar falha ao iniciar o container quando a placa não estiver plugada, nenhum `--device` fica fixo por padrão. Quando for gravar no ESP32 dentro do container, conecte a placa e adicione `"--device=/dev/ttyUSB0"` em `runArgs` no [`.devcontainer/devcontainer.json`](.devcontainer/devcontainer.json) (ou faça o upload usando a porta mapeada).
- **Instalação da Vulkan Layer no Host:** Após compilar os binários `.so` dentro do DevContainer com `--build-only`, instale-os no host sem precisar de compiladores locais:
  ```bash
  ./vulkan_layer/install.sh --install-only
  ```

---

### 1. Gravação do Firmware no ESP32

O firmware é desenvolvido com o **PlatformIO**:

1. Abra a pasta `firmware/ESP32-2432S028` no VS Code com a extensão **PlatformIO IDE** instalada.
2. Conecte a placa ESP32-2432S028 à porta USB do computador.
3. Compile e envie o binário para a placa:
   ```bash
   cd firmware/ESP32-2432S028
   pio run -t upload
   ```
4. Ao inicializar, a tela de espera com o logotipo do Montrics será exibida até que o serviço do host estabeleça conexão.

---

### 2. Compilação e Instalação da Vulkan Layer (Linux / Steam)

Para jogos e benchmarks no Linux:

```bash
cd vulkan_layer
./install.sh                  # Compila (direto em container ou via toolbox) e instala
./install.sh --build-only     # Apenas compila no DevContainer
./install.sh --install-only   # Apenas copia .so/.json já compilados para o host
```
O script compilará a biblioteca de telemetria (64 e 32 bits) e a registrará nos diretórios de camadas implícitas do Vulkan (incluindo compatibilidade com jogos nativos e Steam Flatpak).

#### Ativação opt-in da camada

A camada Vulkan é **opt-in**: ela só é carregada quando `MONTRICS_LAYER_ENABLE=1` está definido no início do processo do jogo. Sem essa variável, o loader não a carrega e nenhum pacote de frame é emitido. Como a variável precisa existir na abertura do cliente/jogo, reinicie o Steam/launcher (e o jogo) após defini-la — defini-la com o processo já aberto não tem efeito.

- **Steam Flatpak:** defina uma vez e reinicie o Steam:
  ```bash
  flatpak override --user --env=MONTRICS_LAYER_ENABLE=1 com.valvesoftware.Steam
  ```
- **Steam nativo/outros launchers:** use as launch options do Steam (`MONTRICS_LAYER_ENABLE=1 %command%`) ou, em `.desktop`/wrapper, `Exec=env MONTRICS_LAYER_ENABLE=1 ...`. Jogos fora de launcher: defina a variável no wrapper que inicia o jogo.
- **Escape hatch por jogo:** `MONTRICS_LAYER_DISABLE=1 %command%` — qualquer valor não vazio desabilita a camada e tem precedência sobre o enable.

O `install.sh` instala as duas cópias (host e Steam Flatpak) dos binários e manifestos de 64 e 32 bits nos diretórios de camadas implícitas do Vulkan.

`MONTRICS_LAYER_DEBUG=1` (log de diagnóstico em `~/montrics_layer.log`) e `MONTRICS_LAYER_PORT` (porta UDP de destino dos pacotes da camada) continuam sendo configuração de runtime da camada, independentes da ativação opt-in.

#### Telemetria OpenGL (jogos GLX/EGL)

Jogos OpenGL não passam pelo loader Vulkan, então a telemetria de quadros usa um shim `LD_PRELOAD` (`libmontrics_gl.so`) ativado **por jogo**, via wrapper. Configure a launch option do jogo no Steam com o caminho absoluto:

```
$HOME/.local/bin/montrics-gl %command%
```

O wrapper prepende o shim ao `LD_PRELOAD` preservando qualquer valor existente (ex.: overlay do Steam) e exporta `MONTRICS_GL_ENABLE=1`; o shim só emite telemetria com essa variável definida, então um preload global acidental permanece inerte. A ativação é por jogo: não há extensão Flatpak nem override global de `LD_PRELOAD` — apenas o processo iniciado pelo wrapper recebe o shim.

O `install.sh` instala as duas variantes (cobertura de 32 e 64 bits — o token `$LIB` do caminho faz o loader de cada jogo escolher a sua) no layout multiarch, tanto no host quanto no app dir do Steam Flatpak quando ele existe (`$HOME/.var/app/com.valvesoftware.Steam/.local/...`):

- 64 bits: `$HOME/.local/lib/montrics/lib/x86_64-linux-gnu/libmontrics_gl.so`
- 32 bits: `$HOME/.local/lib/montrics/lib/i386-linux-gnu/libmontrics_gl.so`
- Wrapper: `$HOME/.local/bin/montrics-gl` (executável), o mesmo caminho impresso pelo `install.sh` como launch option.

Variáveis de runtime do shim:

- `MONTRICS_GL_ENABLE=1` — opt-in por processo, exportada pelo wrapper; sem ela o shim não mede nem emite pacotes.
- `MONTRICS_GL_DEBUG=1` — grava o log de diagnóstico em `~/montrics_gl.log` (sem a variável, nenhum arquivo de log é criado).
- `MONTRICS_LAYER_PORT` — porta UDP de destino dos pacotes (padrão `127.0.0.1:9881`, a mesma da camada Vulkan).

---

### 3. Execução do Serviço do PC Host

O serviço gerencia as dependências via **Poetry**:

```bash
cd service
poetry install
poetry run python daemon.py
```

O daemon lerá as configurações de `~/.config/Montrics/config.toml` (criando o arquivo padrão na primeira execução, onde você deve informar `device_serial_port`), realizará o handshake com o display Montrics, enviará o layout configurado e iniciará o envio das leituras de hardware. Para diagnóstico da camada Vulkan em arquivo (`~/montrics_layer.log`), defina `MONTRICS_LAYER_DEBUG=1`.

---

### 4. Testes e Simulação sem Sensores Ativos

Para testar o display, validar novos layouts ou testar a rotação da tela sem precisar executar jogos ou depender de sensores específicos, utilize o script de simulação:

```bash
# Teste com layout padrão
poetry -C service run python ../scripts/test_sender.py --port /dev/ttyUSB0

# Teste configurando rotação de tela (landscape, landscape_inverted, portrait, portrait_inverted)
poetry -C service run python ../scripts/test_sender.py --rotation landscape_inverted

# Teste com layout customizado em qualquer pasta
poetry -C service run python ../scripts/test_sender.py --layout /caminho/para/meu_layout.yml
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
├── firmware/                  # Firmware para displays embarcados
│   └── ESP32-2432S028/        # Projeto PlatformIO para Cheap Yellow Display (CYD)
├── layouts/                   # Layouts oficiais e nativos do projeto
│   └── default_320x240/       # Layout padrão horizontal de 320x240 pixels
├── scripts/                   # Utilitários de desenvolvimento e teste
│   ├── test_sender.py         # Simulador de telemetria e teste de layout via serial
│   └── export_lvgl_icon.py    # Utilitário para exportar e validar ícones LVGL
├── service/                   # Serviço daemon em Python para o PC Host
│   ├── config/                # Gerenciamento de configurações do daemon
│   ├── device/                # Comunicação serial e conversor de imagens LVGL
│   └── hardware_monitor/      # Provedores de métricas de CPU, GPU e quadros
└── vulkan_layer/              # Camada nativa Vulkan em C para telemetria gráfica
```

---

## Licença

Projeto desenvolvido para monitoramento de hardware aberto, de alto desempenho e extensível. Consulte os arquivos individuais de cada módulo para mais informações sobre licenças e termos de uso.
