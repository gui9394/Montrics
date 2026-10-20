# Montrics - Monitor de Hardware

Montrics é um projeto para exibir dados de telemetria de um PC (uso de CPU, GPU, RAM, VRAM, FPS, FPS Mínimo e FT) em displays externos através de comunicação serial rápida. O sistema é composto por um serviço rodando no PC Host que captura as métricas e envia para um firmware embarcado no display.

---

## Arquitetura do Sistema

O projeto é dividido em duas partes principais:

1. **PC Host (Serviço de Coleta):** Um aplicativo rodando no PC (Windows/Linux) responsável por varrer as portas seriais do sistema, descobrir o display Montrics via handshake, capturar os dados dos sensores de hardware e enviar os pacotes JSON pela porta USB (Serial).
2. **Display/Firmware:** Um firmware embarcado, atualmente implementado para a placa ESP32-2432S028 ("Cheap Yellow Display"), que faz a leitura não-bloqueante da porta Serial, responde a requisições de varredura `device_search`, deserializa o JSON e desenha a interface gráfica em tempo real usando a biblioteca LVGL 8.

---

## Design e Alinhamento da Interface (UI)

- **Orientação:** Exclusivamente Horizontal / Landscape (320x240 pixels).
- **Margem Externa:** Simétrica de **12px** nas bordas (Esquerda X=12, Direita X=308, Topo Y=12, Fundo Y=228).
- **Ícones C Customizados:** Ícones nativos 1-bit Alpha em matrizes quadradas de **22x22px** (`cpu.c`, `gpu.c`, `framerate.c`, `frametime.c`) posicionados à esquerda dos títulos.
- **Estrutura de Linhas:**
  - **Linha 1 (CPU & GPU lado a lado):**
    - **CPU (Lado Esquerdo, X=12px .. 154px):** Subtítulos alinhados abaixo do ícone da CPU em `X=12px`. Unidades em `X=123px`. Valores alinhados à direita terminando em `X=120px` (espaço de 3px).
    - **GPU (Lado Direito, X=166px .. 308px):** Subtítulos alinhados abaixo do ícone da GPU em `X=166px`. Unidades em `X=277px`. Valores alinhados à direita terminando em `X=274px` (espaço de 3px).
  - **Linha 2 (Performance & Gráfico):**
    - **Título FPS e Ícone:** Posicionados acima do gráfico no lado esquerdo (`X=12px`, `Y=104px`).
    - **Gráfico Unificado (Lado Esquerdo, X=12px, Y=132px):** Ocupa 216px de largura e 96px de altura, respeitando a margem externa de 12px à esquerda e deixando exatamente 12px de espaço antes da coluna de bolinhas.
    - **Métricas de Performance (Lado Direito, X=240px .. 308px):**
      - Valores (FPS Atual, FPS Mínimo e FT) alinhados à direita terminando em `X=274px` (offset `-46px`), com o primeiro valor alinhado perfeitamente ao topo do gráfico (`Y=132px`).
      - Bolinhas indicadoras (legenda do gráfico) alinhadas na coluna fixa em `X=240px` (na frente/esquerda dos valores).
      - Unidades de medida (`fps`, `↓fps`, `ms`) alinhadas à esquerda em `X=277px` (espaço de 3px).

---

## Protocolo de Comunicação (Serial JSON)

A comunicação utiliza a porta Serial a **115200 bps**.
As mensagens são divididas em **três tipos de payloads**:

---

### 1. Payload de Descoberta (`"type": "device_search"` e `"type": "device_info"`)

#### A. Requisição do Host PC (`"type": "device_search"`):
Enviado pelo PC Host ao abrir e testar cada porta serial do sistema.

```json
{
  "type": "device_search",
  "device": "Montrics"
}
```

#### B. Resposta do Display (`"type": "device_info"`):
Enviado pelo ESP32 imediatamente após receber a requisição `device_search`.

```json
{
  "type": "device_info",
  "device": "Montrics",
  "version": "1.0.0",
  "firmware": "ESP32-2432S028",
  "display": "320x240",
  "protocol_version": 1,
  "device_config_supported": [
    "cpu_title", "cpu_subtitle_1", "cpu_subtitle_2",
    "gpu_title", "gpu_subtitle_1", "gpu_subtitle_2",
    "fps_title", "ft_title",
    "temp_unit", "mem_unit", "freq_unit", "fps_min_unit", "bg_color",
    "cpu_title_color", "cpu_subtitle_1_color", "cpu_subtitle_2_color",
    "cpu_vals_color", "cpu_units_color", "cpu_icon_color",
    "gpu_title_color", "gpu_subtitle_1_color", "gpu_subtitle_2_color",
    "gpu_vals_color", "gpu_units_color", "gpu_icon_color",
    "fps_title_color", "fps_val_color", "fps_unit_color", "fps_chart_color", "fps_icon_color",
    "fps_min_val_color", "fps_min_unit_color",
    "ft_title_color", "ft_val_color", "ft_unit_color", "ft_chart_color", "ft_icon_color"
  ],
  "data_supported": [
    "cpu_use", "cpu_clock", "cpu_temp", "ram_use",
    "gpu_use", "gpu_clock", "gpu_temp", "vram_use",
    "fps", "fps_min", "ft"
  ]
}
```

---

### 2. Payload de Configuração (`"type": "device_config"`)
Enviado no início da conexão (ou quando as configurações de hardware mudarem). Define os títulos, subtítulos, cores e unidades de medida.

```json
{
  "type": "device_config",
  "cpu_title": "CPU",
  "cpu_subtitle_1": "Intel Core",
  "cpu_subtitle_2": "i5 11600K",
  "gpu_title": "GPU",
  "gpu_subtitle_1": "AMD Radeon",
  "gpu_subtitle_2": "RX 6600XT",
  "fps_title": "Framerate",
  "ft_title": "Frametime",
  "temp_unit": "C",
  "mem_unit": "GB",
  "freq_unit": "MHz",
  "fps_min_unit": "↓fps",
  "bg_color": "#000000",
  "cpu_title_color": "#FFFFFF",
  "cpu_subtitle_1_color": "#757575",
  "cpu_subtitle_2_color": "#0068B5",
  "cpu_vals_color":  "#FFFFFF",
  "cpu_units_color": "#B0BEC5",
  "cpu_icon_color":  "#0068B5",
  "gpu_title_color": "#FFFFFF",
  "gpu_subtitle_1_color": "#757575",
  "gpu_subtitle_2_color": "#ED1C24",
  "gpu_vals_color":  "#FFFFFF",
  "gpu_units_color": "#B0BEC5",
  "gpu_icon_color":  "#ED1C24",
  "fps_title_color": "#FFFFFF",
  "fps_chart_color": "#00E676",
  "fps_val_color":   "#00E676",
  "fps_unit_color":  "#B0BEC5",
  "fps_icon_color":  "#00E676",
  "ft_title_color":  "#FFFFFF",
  "ft_chart_color":  "#FFD600",
  "ft_val_color":    "#FFD600",
  "ft_unit_color":   "#B0BEC5",
  "ft_icon_color":   "#FFD600"
}
```

---

### 3. Payload de Telemetria (`"type": "data"`)
Enviado periodicamente (ex: a cada 500ms). Contém apenas as métricas dinâmicas.

```json
{
  "type": "data",
  "cpu_use": 80,
  "cpu_clock": 4.12,
  "cpu_temp": 60,
  "ram_use": 7.4,
  "gpu_use": 80,
  "gpu_clock": 2.32,
  "gpu_temp": 45,
  "vram_use": 7.4,
  "fps": 112,
  "fps_min": 44,
  "ft": 11
}
```

| Chave | Descrição | Tipo | Exemplo |
| :--- | :--- | :--- | :--- |
| `type` | Tipo de mensagem | String | `"data"` |
| `fps` | Framerate atual | Inteiro | `112` |
| `fps_min` | FPS Mínimo (1% Low) | Inteiro | `44` |
| `ft` | Tempo de quadro (ms) | Float/Int | `11` |

---

## Estrutura de Diretórios

- `/firmware/`: Código-fonte dos displays embarcados.
  - `/ESP32-2432S028/`: Firmware para o ESP32-2432S028 (CYD) usando PlatformIO e LVGL 8.
- `/service/`: Serviço daemon em Python para coleta de telemetria do PC Host.
  - Gerenciado via **Poetry** (`pyproject.toml`).
  - Instalação das dependências: `cd service && poetry install`
  - Execução do daemon: `poetry run montrics-daemon` (ou `poetry run python daemon.py`)
- `/scripts/`:
  - `test_sender.py`: Script de teste em Python para enviar payloads JSON pela porta Serial.
  - `resize_icons.py`: Script de conversão para redimensionar ícones C em canvas 20x20px quadrados.
