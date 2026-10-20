#ifndef UI_H
#define UI_H

#include <ArduinoJson.h>
#include <lvgl.h>

void UI_Init();
bool UI_LoadLayout(const JsonDocument& doc);
bool UI_RestoreLayout();
void UI_UpdateData(const JsonDocument& doc);
void UI_SetConnected(bool connected);
bool UI_HasLayout();

// Auxiliares de consulta pública caso necessário
const lv_font_t* UI_GetFontByName(const char* font_name);

#endif // UI_H
