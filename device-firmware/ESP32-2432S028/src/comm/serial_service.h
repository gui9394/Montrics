#ifndef SERIAL_SERVICE_H
#define SERIAL_SERVICE_H

#include <stdint.h>

#ifndef SERIAL_BAUD_RATE
#define SERIAL_BAUD_RATE 460800
#endif

void SerialService_Init(unsigned long baud_rate = SERIAL_BAUD_RATE);
unsigned long SerialService_GetBaudRate();
void SerialService_StartTask(uint8_t core = 0);
bool SerialService_Update();
bool SerialService_IsConnected();
unsigned long SerialService_GetLastUpdateMillis();

#endif // SERIAL_SERVICE_H
