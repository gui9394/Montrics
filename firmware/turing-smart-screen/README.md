# Firmware PcMon - Turing Smart Screen (Revision A)

Firmware para a placa **ESP32-2432S028 (Cheap Yellow Display - CYD)** que emula o protocolo **Turing Smart Screen Revision A (2.8" 320x240)**.

Com este firmware, sua placa CYD se transforma em um display escravo controlado diretamente pelo aplicativo open-source [`turing-smart-screen-python`](https://github.com/mathoudebine/turing-smart-screen-python) rodando no PC (Linux, Windows ou macOS).

---

## Recursos do Firmware

* **Protocolo:** Turing Revision A (Comandos `100`: Brilho, `101`: Rotação, `102`: Bitmap RGB565, `103`: Limpar Tela).
* **Hardware Alvo:** ESP32-2432S028 (CYD 2.8" ILI9341 320x240).
* **Controle de Brilho:** Suporte a PWM nativo no pino GPIO 21 da CYD.
* **Comunicação:** Leitura de alta velocidade com buffer expandido de 4KB na porta USB Serial.
* **Display Driver:** `TFT_eSPI` otimizado para alta taxa de quadros e atualizações parciais de tela.

---

## Como Compilar e Gravar (PlatformIO)

### Requisitos:
* [VS Code](https://code.visualstudio.com/) com a extensão **PlatformIO IDE** ou a CLI do PlatformIO (`pio`).

### Passos:
1. Conecte a placa ESP32-2432S028 via cabo Micro-USB/USB-C ao seu computador.
2. Abra a pasta `firmware/turing-smart-screen` no VS Code / Terminal.
3. Para compilar e gravar via linha de comando:
   ```bash
   pio run -t upload
   ```
4. Para abrir o monitor Serial:
   ```bash
   pio device monitor
   ```

---

## Como Configurar no `turing-smart-screen-python`

No seu PC Host, ao usar o repositório [`turing-smart-screen-python`](https://github.com/mathoudebine/turing-smart-screen-python):

1. Edite o arquivo de configuração `config.yaml`:
   ```yaml
   display:
     REVISION: 2.8inch   # Seleciona o protocolo de 2.8" (Revision A)
     PORT: /dev/ttyUSB0  # No Linux (ou COM3 no Windows)
     BAUDRATE: 115200    # Taxa de comunicação padrão
     ORIENTATION: landscape # 320x240
   ```
2. Execute o script principal no PC:
   ```bash
   python main.py
   ```
3. O PC detectará o ESP32 e começará a enviar os temas e métricas de hardware instantaneamente!
