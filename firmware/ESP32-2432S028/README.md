# Firmware ESP32-2432S028 (CYD)

Este diretório contém o código-fonte do firmware de monitoramento para a placa ESP32-2432S028, popularmente conhecida como "Cheap Yellow Display" (CYD).

## Especificações do Hardware

- **Microcontrolador:** ESP32-WROOM-32
- **Display:** 2.8 polegadas TFT LCD, resolução 320x240 (Orientação Portrait / Retrato 240x320)
- **Driver do Display:** ILI9341
- **Touchscreen:** Desabilitado nesta versão (funcionando como display passivo)

## Bibliotecas Utilizadas

- **PlatformIO / Arduino Framework**
- **TFT_eSPI** de Bodmer (Driver de display de alta performance)
- **LVGL 8** (Light and Versatile Graphics Library, para construção da interface gráfica)
- **ArduinoJson 6/7** (Para o parsing do protocolo de comunicação JSON)

## Design da Interface (UI Layout)

- **Margem Externa:** 12px simétrica em todos os lados (Esquerda X=12, Direita X=228, Topo Y=12, Fundo Y=308).
- **Ícones Customizados:** Ícones C nativos 1-bit Alpha redimensionados para matrizes quadradas de 20x20px em `src/icons/` (`cpu.c`, `gpu.c`, `framerate.c`, `frametime.c`).
- **Coluna de Unidades:** Alinhada à esquerda em `X = 196px` (Montserrat 12 Cinza). O texto mais longo `MHz` termina exatamente em `X = 224px` (4px dentro da borda direita de 228px).
- **Coluna de Valores:** Alinhada à direita em `X = 192px` (`X = -48px`, Montserrat 12 Branco).
- **Recolorização Dinâmica de Ícones:** Todos os ícones suportam recolorização RGB individual via estilo de recolor do LVGL (`cpu_icon_color`, `gpu_icon_color`, `fps_icon_color`, `ft_icon_color`).

## Protocolo & Descoberta Serial

- **Handshake de Descoberta:** Responde a requisições `"device_search"` enviando o pacote `"device_info"` com metadados do hardware e as listas de chaves suportadas (`config_supported` e `data_supported`).
- **Telemetria:** Suporta o recebimento dos pacotes `"config"` e `"data"` (com as chaves `"fps"` e `"ft"`).

## Compilação e Instalação

1. Abra a pasta `firmware/ESP32-2432S028` no VS Code com a extensão do **PlatformIO** instalada.
2. Certifique-se de que a placa está conectada via USB.
3. No painel do PlatformIO, clique em `Build` e depois em `Upload`.
4. O `platformio.ini` já está configurado com as dependências necessárias e a velocidade de upload adequada (115200 bps).

## Estrutura do Código

- `src/main.cpp`: Ponto de entrada, inicialização e loop de tarefas (LVGL + leitura serial).
- `src/display_hal.cpp / .h`: Camada de abstração de hardware para o TFT_eSPI (pinagem e buffer do LVGL).
- `src/serial_comm.cpp / .h`: Leitura não-bloqueante da porta Serial, resposta a `device_search` com `device_info` e parsing JSON dos pacotes `config` e `data`.
- `src/ui.cpp / .h`: Construção da UI no LVGL, alinhamentos, gráficos de linhas e atualização dinâmica de telemetria.
- `src/icons/`: Arquivos C de imagens dos ícones (`cpu.c`, `gpu.c`, `framerate.c`, `frametime.c`).
- `include/User_Setup.h`: Definições customizadas obrigatórias de pinos do display exigidas pelo TFT_eSPI.
