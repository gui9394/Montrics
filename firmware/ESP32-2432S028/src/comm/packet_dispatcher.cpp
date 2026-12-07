#include "comm/packet_dispatcher.h"
#include "comm/frame_codec.h"
#include "ui/ui_manager.h"
#include "hal/display_driver.h"
#include <Arduino.h>

void PacketDispatcher_SendDeviceInfo() {
    JsonDocument doc;
    doc["type"] = "device_info";
    doc["device"] = "Montrics";
    doc["protocol"] = "2.1"; // 2.1 MessagePack binario

    JsonObject screen = doc["screen"].to<JsonObject>();
    screen["rotation"] = DisplayDriver_GetRotation();
    screen["width"] = DisplayDriver_GetWidth();
    screen["height"] = DisplayDriver_GetHeight();

    JsonArray widgets = doc["widgets"].to<JsonArray>();
    widgets.add("label");
    widgets.add("image");
    widgets.add("chart");
    widgets.add("box");
    widgets.add("bar");

    FrameCodec_SendFrame(doc);
}

void PacketDispatcher_SendLayoutAck(bool success, int widget_count, const char* msg) {
    JsonDocument doc;
    doc["type"] = "layout_ack";
    doc["status"] = success ? "ok" : "error";
    doc["widgets_count"] = widget_count;
    doc["free_heap"] = ESP.getFreeHeap();
    if (msg) {
        doc["message"] = msg;
    }

    FrameCodec_SendFrame(doc);
}

void PacketDispatcher_SendConfigAck(bool success, const char* rotation, uint16_t width, uint16_t height, const char* msg) {
    JsonDocument doc;
    doc["type"] = "config_ack";
    doc["status"] = success ? "ok" : "error";

    JsonObject screen = doc["screen"].to<JsonObject>();
    if (rotation) {
        screen["rotation"] = rotation;
    }
    screen["width"] = width;
    screen["height"] = height;

    if (msg) {
        doc["message"] = msg;
    }

    FrameCodec_SendFrame(doc);
}

bool PacketDispatcher_ProcessDoc(const JsonDocument& doc) {
    bool dataUpdated = false;
    const char* type = doc["type"] | "";

    if (strcmp(type, "device_search") == 0 || strcmp(type, "search") == 0 || strcmp(type, "ping") == 0) {
        PacketDispatcher_SendDeviceInfo();
    }
    else if (strcmp(type, "sleep") == 0) {
        if (UI_TryLock(100)) {
            UI_Sleep();
            UI_Unlock();
        }
    }
    else if (strcmp(type, "wake") == 0) {
        if (UI_TryLock(100)) {
            UI_WakeUp();
            UI_Unlock();
        }
    }
    else if (strcmp(type, "config") == 0) {
        bool save = doc["save"] | true;
        bool ok = true;
        const char* err_msg = nullptr;

        if (doc["screen"]["rotation"].is<const char*>()) {
            const char* rot = doc["screen"]["rotation"].as<const char*>();
            if (UI_TryLock(200)) {
                if (!DisplayDriver_SetRotation(rot, save)) {
                    ok = false;
                    err_msg = "Invalid rotation value";
                } else {
                    UI_OnRotationChanged();
                }
                UI_Unlock();
            } else {
                ok = false;
                err_msg = "UI busy during rotation change";
            }
        }

        PacketDispatcher_SendConfigAck(
            ok,
            DisplayDriver_GetRotation(),
            DisplayDriver_GetWidth(),
            DisplayDriver_GetHeight(),
            err_msg
        );
    }
    else if (strcmp(type, "layout_config") == 0 || strcmp(type, "layout") == 0) {
        bool ok = false;
        int count = doc["widgets"].size();
        if (UI_TryLock(500)) {
            ok = UI_LoadLayout(doc);
            UI_Unlock();
        }
        PacketDispatcher_SendLayoutAck(ok, count);
    }
    else if (strcmp(type, "data") == 0) {
        if (UI_TryLock(50)) {
            if (!UI_HasLayout()) {
                if (UI_RestoreLayout()) {
                    UI_UpdateData(doc);
                    dataUpdated = true;
                } else {
                    PacketDispatcher_SendDeviceInfo();
                }
            } else {
                UI_UpdateData(doc);
                dataUpdated = true;
            }
            UI_Unlock();
        }
    }

    return dataUpdated;
}
