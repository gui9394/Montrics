#include "serial_comm.h"
#include "ui.h"
#include <ArduinoJson.h>

static unsigned long lastUpdateMillis = 0;
static const unsigned long TIMEOUT_MILLIS = 3500;
static String rxBuffer = "";

void SerialComm_Init(unsigned long baud_rate) {
    Serial.setRxBufferSize(8192);
    Serial.begin(baud_rate);
    rxBuffer.reserve(4096);
}

void SerialComm_SendDeviceInfo() {
    JsonDocument doc;
    doc["type"] = "device_info";
    doc["device"] = "PcMon";
    doc["protocol"] = "2.0";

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

    serializeJson(doc, Serial);
    Serial.println();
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
    serializeJson(doc, Serial);
    Serial.println();
}

bool SerialComm_Update() {
    bool dataUpdated = false;

    while (Serial.available() > 0) {
        char c = (char)Serial.read();

        if (c == '\n') {
            rxBuffer.trim();
            if (rxBuffer.length() > 0) {
                JsonDocument doc;
                DeserializationError error = deserializeJson(doc, rxBuffer);

                if (!error) {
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
                    else if (strcmp(type, "data") == 0 || doc.containsKey("cpu_use") || doc.containsKey("fps_app")) {
                        UI_UpdateData(doc);
                        lastUpdateMillis = millis();
                        dataUpdated = true;
                    }
                } else {
                    Serial.print("JSON Error: ");
                    Serial.println(error.f_str());
                }
            }
            rxBuffer = "";
        } else if (c != '\r') {
            if (rxBuffer.length() < 8000) {
                rxBuffer += c;
            }
        }
    }

    // Timeout de conexão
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
