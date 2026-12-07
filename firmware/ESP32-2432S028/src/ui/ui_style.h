#ifndef UI_STYLE_H
#define UI_STYLE_H

#include <lvgl.h>
#include <stdint.h>

lv_color_t UI_ParseHexColor(const char* hex_str, lv_color_t default_color = lv_color_white());
lv_align_t UI_ParseAlign(const char* align_str, lv_align_t default_align = LV_ALIGN_TOP_LEFT);
lv_text_align_t UI_ParseTextAlign(const char* align_str, lv_text_align_t default_align = LV_TEXT_ALIGN_LEFT);
uint8_t UI_ParseColorFormat(const char* cf_str);

#endif // UI_STYLE_H
