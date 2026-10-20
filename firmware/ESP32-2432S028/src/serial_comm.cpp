#include "serial_comm.h"
#include "ui.h"
#include <ArduinoJson.h>

static unsigned long lastUpdateMillis = 0;
static const unsigned long TIMEOUT_MILLIS = 3500;

const uint8_t MAGIC_1 = 0xAA;
const uint8_t MAGIC_2 = 0x55;

enum RxState {
    STATE_IDLE,
    STATE_MAGIC_2,
    STATE_LEN_H,
    STATE_LEN_L,
    STATE_PAYLOAD_BIN,
    STATE_JSON_LINE
};

static RxState rxState = STATE_IDLE;
static uint16_t expectedLen = 0;
static uint16_t rxIndex = 0;
static uint8_t rxBuffer[8192];
static String jsonBuffer = "";
static bool lastSenderUsedBinary = false;

void SerialComm_Init(unsigned long baud_rate) {
    Serial.setRxBufferSize(8192);
    Serial.begin(baud_rate);
    jsonBuffer.reserve(4096);
}

void SerialComm_SendFrame(const JsonDocument& doc) {
    size_t len = measureMsgPack(doc);
    uint8_t header[4];
    header[0] = MAGIC_1;
    header[1] = MAGIC_2;
    header[2] = (uint8_t)((len >> 8) & 0xFF);
    header[3] = (uint8_t)(len & 0xFF);
    Serial.write(header, 4);
    serializeMsgPack(doc, Serial);
}

void SerialComm_SendDeviceInfo() {
    JsonDocument doc;
    doc["type"] = "device_info";
    doc["device"] = "PcMon";
    doc["protocol"] = "2.1"; // 2.1 suporta MessagePack e YAML
    doc["format"] = lastSenderUsedBinary ? "msgpack" : "json";

    JsonObject screen = doc["screen"].to<JsonObject>();
    screen["w"] = 320;
    screen["h"] = 240;

    JsonArray fonts = doc["fonts"].to<JsonArray>();
    fonts.add("montserrat_10");
    fonts.add("montserrat_12");
    fonts.add("montserrat_14");
    fonts.add("montserrat_16");
    fonts.add("montserrat_18");
    fonts.add("montserrat_20");
    fonts.add("montserrat_24");
    fonts.add("montserrat_28");
    fonts.add("montserrat_32");
    fonts.add("unscii_8");
    fonts.add("unscii_16");

    JsonArray icons = doc["icons"].to<JsonArray>();
    icons.add("cpu");
    icons.add("gpu");
    icons.add("framerate");
    icons.add("frametime");

    JsonArray widgets = doc["widgets"].to<JsonArray>();
    widgets.add("label");
    widgets.add("icon");
    widgets.add("chart");
    widgets.add("box");
    widgets.add("bar");

    if (lastSenderUsedBinary) {
        SerialComm_SendFrame(doc);
    } else {
        serializeJson(doc, Serial);
        Serial.println();
    }
}

void SerialComm_SendLayoutAck(bool success, int widget_count, const char* msg) {
    JsonDocument doc;
    doc["type"] = "layout_ack";
    doc["status"] = success ? "ok" : "error";
    doc["widgets_count"] = widget_count;
    doc["free_heap"] = ESP.getFreeHeap();
    if (msg) {
        doc["message"] = msg;
    }

    if (lastSenderUsedBinary) {
        SerialComm_SendFrame(doc);
    } else {
        serializeJson(doc, Serial);
        Serial.println();
    }
}

static bool process_received_doc(const JsonDocument& doc) {
    bool dataUpdated = false;
    const char* type = doc["type"] | "";

    if (strcmp(type, "device_search") == 0 || strcmp(type, "search") == 0 || strcmp(type, "ping") == 0) {
        SerialComm_SendDeviceInfo();
    }
    else if (strcmp(type, "layout_config") == 0 || strcmp(type, "layout") == 0) {
        bool ok = UI_LoadLayout(doc);
        int count = doc["widgets"].size();
        SerialComm_SendLayoutAck(ok, count);
        lastUpdateMillis = millis();
    }
    else if (strcmp(type, "data") == 0 || !doc["cpu_use"].isNull() || !doc["fps_app"].isNull()) {
        UI_UpdateData(doc);
        lastUpdateMillis = millis();
        dataUpdated = true;
    }

    return dataUpdated;
}

bool SerialComm_Update() {
    bool dataUpdated = false;

    while (Serial.available() > 0) {
        uint8_t b = (uint8_t)Serial.read();

        switch (rxState) {
            case STATE_IDLE:
                if (b == MAGIC_1) {
                    rxState = STATE_MAGIC_2;
                } else if (b == '{') {
                    jsonBuffer = "{";
                    rxState = STATE_JSON_LINE;
                }
                break;

            case STATE_MAGIC_2:
                if (b == MAGIC_2) {
                    rxState = STATE_LEN_H;
                } else if (b == MAGIC_1) {
                    rxState = STATE_MAGIC_2;
                } else {
                    rxState = STATE_IDLE;
                }
                break;

            case STATE_LEN_H:
                expectedLen = ((uint16_t)b) << 8;
                rxState = STATE_LEN_L;
                break;

            case STATE_LEN_L:
                expectedLen |= b;
                rxIndex = 0;
                if (expectedLen > 0 && expectedLen <= sizeof(rxBuffer)) {
                    rxState = STATE_PAYLOAD_BIN;
                } else {
                    rxState = STATE_IDLE;
                }
                break;

            case STATE_PAYLOAD_BIN:
                rxBuffer[rxIndex++] = b;
                if (rxIndex >= expectedLen) {
                    JsonDocument doc;
                    DeserializationError err = deserializeMsgPack(doc, rxBuffer, expectedLen);
                    if (!err) {
                        lastSenderUsedBinary = true;
                        if (process_received_doc(doc)) {
                            dataUpdated = true;
                        }
                    } else {
                        Serial.print("MsgPack Error: ");
                        Serial.println(err.f_str());
                    }
                    rxState = STATE_IDLE;
                }
                break;

            case STATE_JSON_LINE:
                if (b == '\n') {
                    jsonBuffer.trim();
                    if (jsonBuffer.length() > 0) {
                        JsonDocument doc;
                        DeserializationError err = deserializeJson(doc, jsonBuffer);
                        if (!err) {
                            lastSenderUsedBinary = false;
                            if (process_received_doc(doc)) {
                                dataUpdated = true;
                            }
                        } else {
                            Serial.print("JSON Error: ");
                            Serial.println(err.f_str());
                        }
                    }
                    jsonBuffer = "";
                    rxState = STATE_IDLE;
                } else if (b != '\r') {
                    if (jsonBuffer.length() < 8000) {
                        jsonBuffer += (char)b;
                    }
                }
                break;
        }
    }

    if (lastUpdateMillis > 0 && (millis() - lastUpdateMillis > TIMEOUT_MILLIS)) {
        UI_SetConnected(false);
    }

    return dataUpdated;
}

bool SerialComm_IsConnected() {
    return (lastUpdateMillis > 0) && (millis() - lastUpdateMillis <= TIMEOUT_MILLIS) && UI_HasLayout();
}

unsigned long SerialComm_GetLastUpdateMillis() {
    return lastUpdateMillis;
}
