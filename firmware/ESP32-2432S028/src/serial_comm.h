#ifndef SERIAL_COMM_H
#define SERIAL_COMM_H

#include <Arduino.h>

void SerialComm_Init(unsigned long baud_rate = 115200);
bool SerialComm_Update();
void SerialComm_SendDeviceInfo();
void SerialComm_SendLayoutAck(bool success, int widget_count, const char* msg = nullptr);
bool SerialComm_IsConnected();
unsigned long SerialComm_GetLastUpdateMillis();

#endif // SERIAL_COMM_H
