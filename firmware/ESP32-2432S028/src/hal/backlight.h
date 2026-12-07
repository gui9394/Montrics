#ifndef BACKLIGHT_H
#define BACKLIGHT_H

#include <stdbool.h>

#define CYD_BL_PIN 21

void Backlight_Init();
void Backlight_Set(bool enable);

#endif // BACKLIGHT_H
