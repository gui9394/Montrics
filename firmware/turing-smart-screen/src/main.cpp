#include <Arduino.h>
#include <TFT_eSPI.h>
#include "turing_protocol.h"

// Instância do Display
TFT_eSPI tft = TFT_eSPI();

// Configurações do PWM de Backlight (GPIO 21)
#define BACKLIGHT_PIN 21
#define PWM_CHANNEL   0
#define PWM_FREQ      5000
#define PWM_RES       8

// Buffer de recepção de pixels em pedaços para máxima velocidade
#define CHUNK_PIXELS 2048
uint16_t pixelBuffer[CHUNK_PIXELS];

void setBrightness(uint8_t percent) {
    if (percent > 100) percent = 100;
    uint32_t duty = (percent * 255) / 100;
    ledcWrite(PWM_CHANNEL, duty);
}

void setup() {
    // Configura a porta Serial com 115200 baud padrão e buffer expandido de 8KB
    Serial.setRxBufferSize(8192);
    Serial.begin(115200);
    Serial.setTimeout(50);

    // Inicializa o controle PWM do Backlight
    ledcSetup(PWM_CHANNEL, PWM_FREQ, PWM_RES);
    ledcAttachPin(BACKLIGHT_PIN, PWM_CHANNEL);
    setBrightness(100); // 100% de brilho ao iniciar

    // Inicializa o Display TFT
    tft.init();
    tft.setRotation(1); // Modo Landscape (320x240) por padrão
    tft.fillScreen(TFT_BLACK);

    // Exibe tela inicial temporária
    tft.setTextColor(TFT_WHITE, TFT_BLACK);
    tft.setTextDatum(MC_DATUM);
    tft.drawString("PcMon - Turing Rev A", 160, 100, 4);
    tft.drawString("Aguardando Serial...", 160, 140, 2);
}

void readBitmapPixels(uint16_t x, uint16_t y, uint16_t w, uint16_t h) {
    uint16_t maxWidth  = tft.width();
    uint16_t maxHeight = tft.height();

    uint16_t drawW = w;
    uint16_t drawH = h;
    if (x < maxWidth && x + drawW > maxWidth)  drawW = maxWidth - x;
    if (y < maxHeight && y + drawH > maxHeight) drawH = maxHeight - y;

    uint32_t totalPixels = (uint32_t)w * h;
    if (totalPixels == 0) return;

    // Se estiver totalmente fora dos limites, consome os bytes de pixel da serial sem desenhar
    if (x >= maxWidth || y >= maxHeight || drawW == 0 || drawH == 0) {
        uint32_t bytesToSkip = totalPixels * 2;
        uint8_t dummy[128];
        while (bytesToSkip > 0) {
            int avail = Serial.available();
            if (avail > 0) {
                int toRead = min((uint32_t)avail, min((uint32_t)sizeof(dummy), bytesToSkip));
                int count = Serial.readBytes((char*)dummy, toRead);
                bytesToSkip -= count;
            } else {
                yield();
            }
        }
        return;
    }

    tft.startWrite();
    tft.setAddrWindow(x, y, drawW, drawH);

    uint32_t pixelsRead = 0;
    while (pixelsRead < totalPixels) {
        uint32_t chunk = totalPixels - pixelsRead;
        if (chunk > CHUNK_PIXELS) chunk = CHUNK_PIXELS;

        uint32_t bytesNeeded = chunk * 2;
        uint32_t bytesRead = 0;
        uint8_t* bytePtr = (uint8_t*)pixelBuffer;

        uint32_t startMs = millis();
        while (bytesRead < bytesNeeded) {
            int avail = Serial.available();
            if (avail > 0) {
                int toRead = min((uint32_t)avail, bytesNeeded - bytesRead);
                int count = Serial.readBytes((char*)(bytePtr + bytesRead), toRead);
                if (count > 0) {
                    bytesRead += count;
                    startMs = millis();
                }
            } else {
                if (millis() - startMs > 1000) {
                    tft.endWrite();
                    return;
                }
                yield();
            }
        }

        tft.pushColors(pixelBuffer, chunk, true);
        pixelsRead += chunk;
    }

    tft.endWrite();
}

void loop() {
    if (Serial.available() >= 1) {
        uint8_t firstByte = Serial.peek();

        // 1. FORMATO DIRETO (8 Bytes / 1 Byte de comando): [cmd, x (2B), y (2B), p3 (2B), p4 (2B)]
        if (firstByte == CMD_ALT_DISPLAY_BITMAP || firstByte == CMD_DISPLAY_BITMAP) {
            Serial.read(); // Consome o byte do comando
            uint32_t waitMs = millis();
            while (Serial.available() < 8) {
                if (millis() - waitMs > 500) return;
                yield();
            }
            uint16_t x  = (Serial.read() << 8) | Serial.read();
            uint16_t y  = (Serial.read() << 8) | Serial.read();
            uint16_t p3 = (Serial.read() << 8) | Serial.read();
            uint16_t p4 = (Serial.read() << 8) | Serial.read();

            uint16_t maxWidth  = tft.width();
            uint16_t maxHeight = tft.height();

            uint16_t w = (p3 >= x && p3 < maxWidth)  ? (p3 - x + 1) : p3;
            uint16_t h = (p4 >= y && p4 < maxHeight) ? (p4 - y + 1) : p4;

            readBitmapPixels(x, y, w, h);
            return;
        }

        if (firstByte == CMD_ALT_SET_BRIGHTNESS || firstByte == CMD_SET_BRIGHTNESS) {
            Serial.read();
            uint32_t waitMs = millis();
            while (Serial.available() < 1) {
                if (millis() - waitMs > 500) return;
                yield();
            }
            uint8_t b = Serial.read();
            if (b > 100) b = (uint8_t)((255 - b) * 100 / 255);
            setBrightness(b);
            return;
        }

        if (firstByte == CMD_ALT_SET_ORIENTATION || firstByte == CMD_SET_ORIENTATION) {
            Serial.read();
            uint32_t waitMs = millis();
            while (Serial.available() < 1) {
                if (millis() - waitMs > 500) return;
                yield();
            }
            uint8_t ori = Serial.read();
            switch (ori) {
                case 0: tft.setRotation(0); break;
                case 1: tft.setRotation(2); break;
                case 2: tft.setRotation(1); break;
                case 3: tft.setRotation(3); break;
                default: tft.setRotation(1); break;
            }
            return;
        }

        if (firstByte == CMD_CLEAR_SCREEN) {
            Serial.read();
            uint32_t waitMs = millis();
            while (Serial.available() < 3) {
                if (millis() - waitMs > 500) return;
                yield();
            }
            uint8_t r = Serial.read();
            uint8_t g = Serial.read();
            uint8_t b = Serial.read();
            tft.fillScreen(tft.color565(r, g, b));
            return;
        }

        // 2. FORMATO NATIVO LcdCommRevA (6 Bytes bitpacked): [b0, b1, b2, b3, b4, cmd]
        if (Serial.available() >= 6) {
            uint8_t header[6];
            Serial.readBytes((char*)header, 6);

            uint8_t cmd = header[5];

            if (cmd == CMD_ALT_DISPLAY_BITMAP || cmd == CMD_DISPLAY_BITMAP) {
                uint16_t x  = (header[0] << 2) | (header[1] >> 6);
                uint16_t y  = ((header[1] & 0x3F) << 4) | (header[2] >> 4);
                uint16_t ex = ((header[2] & 0x0F) << 6) | (header[3] >> 2);
                uint16_t ey = ((header[3] & 0x03) << 8) | header[4];

                uint16_t w = (ex >= x) ? (ex - x + 1) : 1;
                uint16_t h = (ey >= y) ? (ey - y + 1) : 1;

                readBitmapPixels(x, y, w, h);
            } else if (cmd == CMD_CLEAR_SCREEN || cmd == CMD_RESET) {
                tft.fillScreen(TFT_BLACK);
            } else if (cmd == CMD_ALT_SET_BRIGHTNESS) {
                uint8_t b = header[0];
                if (b > 100) b = (uint8_t)((255 - b) * 100 / 255);
                setBrightness(b);
            } else if (cmd == CMD_ALT_SET_ORIENTATION) {
                uint8_t ori = header[0];
                switch (ori) {
                    case 0: tft.setRotation(0); break;
                    case 1: tft.setRotation(2); break;
                    case 2: tft.setRotation(1); break;
                    case 3: tft.setRotation(3); break;
                    default: tft.setRotation(1); break;
                }
            }
        }
    }
}
