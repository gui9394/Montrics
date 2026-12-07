#include "hal/backlight.h"
#include <Arduino.h>

void Backlight_Init() {
    pinMode(CYD_BL_PIN, OUTPUT);
    digitalWrite(CYD_BL_PIN, LOW); // Inicia desligado
}

void Backlight_Set(bool enable) {
    digitalWrite(CYD_BL_PIN, enable ? HIGH : LOW);
}
