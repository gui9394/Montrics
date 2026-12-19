# Firmware ESP32-2432S028 (CYD)

Este diretório contém o código-fonte do firmware de monitoramento para a placa ESP32-2432S028, popularmente conhecida como "Cheap Yellow Display" (CYD).

## Especificações do Hardware

- **Microcontrolador:** ESP32-WROOM-32
- **Display:** 2.8 polegadas TFT LCD, resolução 320x240 / 240x320 com suporte a rotação dinâmica (Landscape, Landscape Inverted, Portrait, Portrait Inverted)
- **Driver do Display:** ILI9341 com rotação por hardware e aceleração SPI DMA com buffer duplo
- **Arquitetura Multiprocessamento:** FreeRTOS Dual-Core (Core 0 para I/O Serial e MessagePack, Core 1 para renderização LVGL 8 com proteção thread-safe)
- **Velocidade de Comunicação:** 460.800 bps padrão (com fallback automático para 115.200 bps)
- **Persistência:** Memória Flash NVS (Preferences) para inicializar na orientação correta mesmo após desligamento
- **Touchscreen:** Desabilitado nesta versão (funcionando como display passivo)

## Bibliotecas Utilizadas

- **PlatformIO / Arduino Framework**
- **TFT_eSPI** de Bodmer (Driver de display de alta performance)
- **LVGL 8** (Light and Versatile Graphics Library, para construção da interface gráfica)
- **ArduinoJson 6/7** (Para o parsing do protocolo de comunicação JSON)

## Design da Interface (UI Layout)

- **Margem Externa:** 12px simétrica em todos os lados (Esquerda X=12, Direita X=228, Topo Y=12, Fundo Y=308).
- **Ícones Dinâmicos:** Suporte a ícones recebidos dinamicamente do host via MessagePack (`alpha_1bit`, `alpha_8bit`, `true_color`, `true_color_alpha`), sem necessidade de ícones pré-compilados em flash.
- **Coluna de Unidades:** Alinhada à esquerda em `X = 196px` (Montserrat 12 Cinza). O texto mais longo `MHz` termina exatamente em `X = 224px` (4px dentro da borda direita de 228px).
- **Coluna de Valores:** Alinhada à direita em `X = 192px` (`X = -48px`, Montserrat 12 Branco).
- **Recolorização Dinâmica de Ícones:** Todos os ícones suportam recolorização RGB individual via estilo de recolor do LVGL (`cpu_icon_color`, `gpu_icon_color`, `fps_icon_color`, `ft_icon_color`).

## Protocolo & Descoberta Serial

- **Handshake de Descoberta:** Responde a requisições `"device_search"` enviando o pacote `"device_info"` com metadados do hardware (`screen.rotation`, `screen.width`, `screen.height`).
- **Configuração Dinâmica:** Suporta o recebimento do pacote `"config"` com `"screen": {"rotation": "landscape" | "landscape_inverted" | "portrait" | "portrait_inverted"}`, aplicando a rotação imediatamente em execução e persistindo em NVS.
- **Telemetria:** Suporta o recebimento dos pacotes `"layout_config"` (definição da UI) e `"data"` (atualização em tempo real das métricas).

## Compilação e Instalação

1. Abra o repositório no **DevContainer** (que já inclui PlatformIO CLI e extensão `platformio.platformio-ide`) ou abra a pasta `device-firmware/ESP32-2432S028` no VS Code com a extensão **PlatformIO**.
2. Para apenas compilar via CLI dentro do DevContainer:
   ```bash
   pio run -d device-firmware/ESP32-2432S028
   ```
3. Para gravar na placa via USB dentro do DevContainer, conecte o ESP32, adicione `"--device=/dev/ttyUSB0"` em `runArgs` no `.devcontainer/devcontainer.json` e execute `pio run -d device-firmware/ESP32-2432S028 -t upload` (ou clique em `Build` e `Upload` no painel do PlatformIO).
4. O `platformio.ini` já está configurado com as dependências necessárias e a velocidade de comunicação adequada (460800 bps).

## Estrutura do Código Modular

O código-fonte do firmware está organizado em 3 camadas sob `src/`:

- `src/main.cpp`: Ponto de entrada enxuto, inicialização e loop de tarefas no Core 1 com sincronização thread-safe.
- `src/hal/`: Camada de Abstração de Hardware
  - `display_driver.cpp / .h`: Driver do display TFT (TFT_eSPI), rotação e buffer de flush do LVGL.
  - `backlight.cpp / .h`: Controle do pino GPIO de iluminação de fundo (CYD_BL_PIN 21).
  - `config_storage.cpp / .h`: Persistência de configurações (orientação de tela) na Flash NVS via `Preferences`.
- `src/comm/`: Comunicação e Protocolo Binário
  - `frame_codec.cpp / .h`: Máquina de estados de framing binário (`0xAA 0x55` + 2 bytes de tamanho) e serialização/deserialização MessagePack.
  - `packet_dispatcher.cpp / .h`: Despacho e tratamento de mensagens (`device_search`, `config`, `layout`, `data`, `sleep`, `wake`).
  - `serial_service.cpp / .h`: Tarefa dedicada no Core 0 (FreeRTOS) e watchdog de timeout de inatividade (2s).
- `src/ui/`: Motor de Interface Gráfica (LVGL 8)
  - `ui_manager.cpp / .h`: Mutex recursivo FreeRTOS, ciclo de vida da UI (sono/despertar, rotação) e cache de layout/dados.
  - `ui_splash.cpp / .h`: Renderização da tela inicial de abertura (2s) com logo oficial Montrics e taxa de transmissão.
  - `ui_widget_factory.cpp / .h`: Construção da árvore de widgets (label, image, chart, box, bar) a partir do layout JSON.
  - `ui_binding_manager.cpp / .h`: Atualização reativa de valores, controle de visibilidade (`condition`) e auto-escala dinâmica de gráficos.
  - `ui_font_manager.cpp / .h`: Suporte a fontes dinâmicas binárias com busca binária de glifos.
  - `ui_image_manager.cpp / .h`: Gerenciamento e ciclo de vida de imagens/ícones dinâmicos em memória heap.
  - `ui_expression.cpp / .h`: Motor de avaliação léxica de expressões dinâmicas (`!`, `>`, `<`, `>=`, `<=`, truthy).
  - `ui_format.cpp / .h`: Formatadores numéricos e booleanos (`{val}`, `%d`, `%.1f`, `%s`).
  - `ui_style.cpp / .h`: Parsers de cores hexadecimais, alinhamento e formatos de cor.
- `src/icons/`:
  - `montrics.c`: Bitmaps compilados do logotipo oficial Montrics em 1-bit.
- `include/User_Setup.h`: Definições customizadas obrigatórias de pinos do display exigidas pelo TFT_eSPI.
