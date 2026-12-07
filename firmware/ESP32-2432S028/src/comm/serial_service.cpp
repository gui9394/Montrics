#include "comm/serial_service.h"
#include "comm/frame_codec.h"
#include "comm/packet_dispatcher.h"
#include "ui/ui_manager.h"
#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

static unsigned long lastUpdateMillis = 0;
static const unsigned long TIMEOUT_MILLIS = 2000;
static unsigned long currentBaudRate = SERIAL_BAUD_RATE;

void SerialService_Init(unsigned long baud_rate) {
    currentBaudRate = baud_rate;
    FrameCodec_Init();
    Serial.setRxBufferSize(16384);
    Serial.begin(baud_rate);
    lastUpdateMillis = 0;
}

unsigned long SerialService_GetBaudRate() {
    return currentBaudRate;
}

bool SerialService_Update() {
    bool dataUpdated = false;
    JsonDocument doc;

    while (Serial.available() > 0) {
        lastUpdateMillis = millis(); // Mantém o watchdog vivo enquanto houver dados seriais chegando (evita timeout durante envio de layouts grandes)
        uint8_t b = (uint8_t)Serial.read();

        if (FrameCodec_ProcessByte(b, doc)) {
            if (PacketDispatcher_ProcessDoc(doc)) {
                dataUpdated = true;
            }
            doc.clear();
            lastUpdateMillis = millis();
        }
    }

    // Timeout de inatividade (2 segundos tanto no boot quanto durante operação)
    // Só entra em repouso se a tela de splash inicial não estiver ativa
    if (!UI_IsSplashActive() && lastUpdateMillis > 0 && (millis() - lastUpdateMillis > TIMEOUT_MILLIS)) {
        lastUpdateMillis = 0;
        if (UI_TryLock(100)) {
            UI_Sleep();
            UI_Unlock();
        }
    }

    return dataUpdated;
}

bool SerialService_IsConnected() {
    return (lastUpdateMillis > 0) && (millis() - lastUpdateMillis <= TIMEOUT_MILLIS) && UI_HasLayout();
}

unsigned long SerialService_GetLastUpdateMillis() {
    return lastUpdateMillis;
}

static void serialTask(void* param) {
    for (;;) {
        SerialService_Update();
        vTaskDelay(pdMS_TO_TICKS(2));
    }
}

void SerialService_StartTask(uint8_t core) {
    xTaskCreatePinnedToCore(
        serialTask,
        "SerialTask",
        8192,
        NULL,
        2,     // Prioridade 2
        NULL,
        core   // Core 0
    );
}
