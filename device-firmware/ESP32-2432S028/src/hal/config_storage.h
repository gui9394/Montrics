#ifndef CONFIG_STORAGE_H
#define CONFIG_STORAGE_H

#include <Arduino.h>

void ConfigStorage_Init();
String ConfigStorage_GetRotation(const char* default_rot = "landscape");
bool ConfigStorage_SetRotation(const char* rotation);

#endif // CONFIG_STORAGE_H
