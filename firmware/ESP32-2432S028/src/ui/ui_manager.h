#ifndef UI_MANAGER_H
#define UI_MANAGER_H

#include <ArduinoJson.h>
#include <lvgl.h>

#ifndef SERIAL_BAUD_RATE
#define SERIAL_BAUD_RATE 460800
#endif

// Mutex & Sincronização Thread-Safe (FreeRTOS)
void UI_Lock();
void UI_Unlock();
bool UI_TryLock(uint32_t timeout_ms = 50);

// Ciclo de Vida e Estados
void UI_Init(unsigned long baud_rate = SERIAL_BAUD_RATE);
void UI_SetBaudRate(unsigned long baud_rate);
void UI_Update();
void UI_Sleep();
void UI_WakeUp();
bool UI_IsSleeping();
bool UI_IsSplashActive();
void UI_SetConnected(bool connected);
void UI_OnRotationChanged();

// Carregamento de Layout e Aplicação de Dados
bool UI_LoadLayout(const JsonDocument& doc);
bool UI_RestoreLayout();
void UI_UpdateData(const JsonDocument& doc);
bool UI_HasLayout();

// Consulta de Fontes
const lv_font_t* UI_GetFontByName(const char* font_name);

#endif // UI_MANAGER_H
