# Firmware ESP32-2432S028 (CYD)

Este diretório contém o código-fonte do firmware de monitoramento para a placa ESP32-2432S028, popularmente conhecida como "Cheap Yellow Display" (CYD).

## Especificações do Hardware

- **Microcontrolador:** ESP32-WROOM-32
- **Display:** 2.8 polegadas TFT LCD, resolução 320x240
- **Driver do Display:** ILI9341
- **Touchscreen:** Desabilitado nesta versão (funcionará apenas como display passivo)

## Bibliotecas Utilizadas

- **PlatformIO / Arduino Framework**
- **TFT_eSPI** de Bodmer (Driver de display de alta performance)
- **LVGL** (Light and Versatile Graphics Library, para construção da interface gráfica)
- **ArduinoJson** (Para o parsing do protocolo de comunicação JSON)

## Compilação e Instalação

1. Abra a pasta `firmware/ESP32-2432S028` no VS Code com a extensão do **PlatformIO** instalada.
2. Certifique-se de que a placa está conectada via USB.
3. No painel do PlatformIO, clique em `Build` e depois em `Upload`.
4. O `platformio.ini` já está configurado com as dependências necessárias e a velocidade de upload adequada.

## Estrutura do Código

- `src/main.cpp`: Ponto de entrada, inicialização e loop de tarefas (LVGL + leitura serial).
- `src/display_hal.cpp / .h`: Camada de abstração de hardware para o TFT_eSPI (pinagem e buffer do LVGL).
- `src/serial_comm.cpp / .h`: Leitura não-bloqueante da porta Serial e deserialização JSON.
- `src/ui.cpp / .h`: Lógica de desenho e atualização dos componentes de interface na tela.
- `include/User_Setup.h`: Definições customizadas obrigatórias de pinos do display exigidas pelo TFT_eSPI.
