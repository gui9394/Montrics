# PcMon - Monitor de Hardware

PcMon é um projeto para exibir dados de telemetria de um PC (como uso de CPU, RAM, GPU e Framerate) em displays externos através de uma comunicação serial rápida. O sistema é composto por um serviço rodando no PC que extrai os dados e envia para um firmware embarcado na tela.

## Arquitetura do Sistema

O projeto é dividido em duas partes principais:

1. **PC Host (Serviço de Coleta):** Um aplicativo rodando no PC (Windows/Linux) responsável por capturar dados dos sensores de hardware (temperatura, clock, uso de memória) e framerate (FPS) da aplicação em foco. Esse serviço formata os dados em um pacote JSON e envia pela porta USB (Serial) para o microcontrolador.
2. **Display/Firmware:** Um firmware embarcado, atualmente implementado para a placa ESP32-2432S028, que recebe, faz o parsing (leitura) dos dados e desenha a interface gráfica em tempo real usando a biblioteca LVGL.

## Protocolo de Comunicação (Serial JSON)

A comunicação utiliza a porta Serial a **115200 bps**.
Para otimizar o tráfego, as mensagens são divididas em **dois tipos de payloads**:

---

### 1. Payload de Configuração (`"type": "config"`)
Enviado no início da conexão (ou quando as configurações de hardware mudarem). Define os títulos, subtítulos, cores e unidades de medida.

```json
{
  "type": "config",
  "cpu_title": "CPU",
  "cpu_subtitle_1": "Intel Core",
  "cpu_subtitle_2": "i5 11600K",
  "gpu_title": "GPU",
  "gpu_subtitle_1": "AMD Radeon",
  "gpu_subtitle_2": "RX 6600XT",
  "framerate_title": "Framerate",
  "frametime_title": "Frametime",
  "temp_unit": "C",
  "mem_unit": "GB",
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

| Chave | Descrição | Tipo | Padrão |
| :--- | :--- | :--- | :--- |
| `cpu_title` | Título da Seção CPU | String | `"CPU"` |
| `cpu_subtitle_1` | Subtítulo 1 da CPU | String | `""` |
| `cpu_subtitle_2` | Subtítulo 2 da CPU | String | `""` |
| `gpu_title` | Título da Seção GPU | String | `"GPU"` |
| `gpu_subtitle_1` | Subtítulo 1 da GPU | String | `""` |
| `gpu_subtitle_2` | Subtítulo 2 da GPU | String | `""` |
| `framerate_title` | Título do Framerate | String | `"Framerate"` |
| `frametime_title` | Título do Frametime | String | `"Frametime"` |
| `bg_color` | Cor do Fundo da Tela | Hex | `"#000000"` |
| `cpu_title_color` | Cor do Título da CPU | Hex | `"#FFFFFF"` |
| `cpu_subtitle_1_color` | Cor do Subtítulo 1 da CPU | Hex | `"#888888"` |
| `cpu_subtitle_2_color` | Cor do Subtítulo 2 da CPU | Hex | `"#888888"` |
| `cpu_vals_color`  | Cor dos Números da CPU | Hex | `"#FFFFFF"` |
| `cpu_units_color` | Cor das Unidades da CPU | Hex | `"#888888"` |
| `cpu_icon_color`  | Cor do Ícone da CPU | Hex | `"#00E5FF"` |
| `gpu_title_color` | Cor do Título da GPU | Hex | `"#FFFFFF"` |
| `gpu_subtitle_1_color` | Cor do Subtítulo 1 da GPU | Hex | `"#888888"` |
| `gpu_subtitle_2_color` | Cor do Subtítulo 2 da GPU | Hex | `"#888888"` |
| `gpu_vals_color`  | Cor dos Números da GPU | Hex | `"#FFFFFF"` |
| `gpu_units_color` | Cor das Unidades da GPU | Hex | `"#888888"` |
| `gpu_icon_color`  | Cor do Ícone da GPU | Hex | `"#FF5252"` |
| `fps_title_color` | Cor do Título Framerate | Hex | `"#FFFFFF"` |
| `fps_val_color`   | Cor do Valor do Framerate | Hex | `"#FFFFFF"` |
| `fps_unit_color`  | Cor da Unidade ("fps") | Hex | `"#888888"` |
| `fps_chart_color` | Cor da Linha/Área do Gráfico FPS | Hex | `"#FFFFFF"` |
| `fps_icon_color`  | Cor do Ícone do Framerate | Hex | `"#00E676"` |
| `ft_title_color`  | Cor do Título Frametime | Hex | `"#FFFFFF"` |
| `ft_val_color`    | Cor do Valor do Frametime | Hex | `"#FFFFFF"` |
| `ft_unit_color`   | Cor da Unidade ("ms") | Hex | `"#888888"` |
| `ft_chart_color`  | Cor da Linha/Área do Gráfico FT | Hex | `"#FFFFFF"` |
| `ft_icon_color`   | Cor do Ícone do Frametime | Hex | `"#FFD600"` |

---

### 2. Payload de Telemetria (`"type": "data"`)
Enviado periodicamente (ex: a cada 500ms). Contém apenas as métricas dinâmicas.

```json
{
  "type": "data",
  "cpu_use": 80,
  "cpu_clock": 4124,
  "cpu_temp": 60,
  "ram_use": 7.4,
  "gpu_use": 80,
  "gpu_clock": 2324,
  "gpu_temp": 45,
  "vram_use": 7.4,
  "framerate": 112,
  "frametime": 11
}
```

| Chave | Descrição | Tipo | Exemplo |
| :--- | :--- | :--- | :--- |
| `type` | Tipo de mensagem | String | `"data"` |
| `cpu_use` | Uso da CPU (%) | Inteiro | `80` |
| `cpu_clock`| Clock da CPU (MHz)| Inteiro | `4124` |
| `cpu_temp` | Temperatura CPU | Inteiro | `60` |
| `ram_use` | Uso de RAM | Float | `7.4` |
| `gpu_use` | Uso da GPU (%) | Inteiro | `80` |
| `gpu_clock`| Clock da GPU (MHz)| Inteiro | `2324` |
| `gpu_temp` | Temperatura GPU | Inteiro | `45` |
| `vram_use` | Uso de VRAM | Float | `7.4` |
| `framerate` | Framerate atual (FPS) | Inteiro | `112` |
| `frametime`| Tempo de quadro (ms)| Float/Int | `11` |

---

## Estrutura de Diretórios

- `/firmware/`: Contém as implementações embarcadas para os displays.
  - `/ESP32-2432S028/`: Implementação para o "Cheap Yellow Display" usando LVGL e TFT_eSPI.
- `/scripts/`: Scripts auxiliares em Python (ex: `test_sender.py`, `resize_icons.py`).
