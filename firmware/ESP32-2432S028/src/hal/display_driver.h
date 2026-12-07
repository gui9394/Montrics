#ifndef DISPLAY_DRIVER_H
#define DISPLAY_DRIVER_H

#include <stdint.h>
#include <stdbool.h>

void DisplayDriver_Init();
void DisplayDriver_ClearScreen();
void DisplayDriver_DMAWait();

bool DisplayDriver_SetRotation(const char* rotation_name, bool saveToNVS = true);
const char* DisplayDriver_GetRotation();
uint16_t DisplayDriver_GetWidth();
uint16_t DisplayDriver_GetHeight();

#endif // DISPLAY_DRIVER_H
