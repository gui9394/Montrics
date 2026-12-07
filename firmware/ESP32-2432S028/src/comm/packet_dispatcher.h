#ifndef PACKET_DISPATCHER_H
#define PACKET_DISPATCHER_H

#include <ArduinoJson.h>

bool PacketDispatcher_ProcessDoc(const JsonDocument& doc);
void PacketDispatcher_SendDeviceInfo();
void PacketDispatcher_SendLayoutAck(bool success, int widget_count, const char* msg = nullptr);
void PacketDispatcher_SendConfigAck(bool success, const char* rotation, uint16_t width, uint16_t height, const char* msg = nullptr);

#endif // PACKET_DISPATCHER_H
