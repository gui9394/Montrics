#ifndef UI_FORMAT_H
#define UI_FORMAT_H

#include <Arduino.h>
#include <ArduinoJson.h>

void UI_FormatLabelBool(bool b, const String& format, char* out, size_t max_len);
void UI_FormatLabelFloat(float f, const String& format, char* out, size_t max_len);
void UI_FormatLabelValue(const JsonVariantConst& v, const String& format, char* out, size_t max_len);

#endif // UI_FORMAT_H
