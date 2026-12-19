#ifndef UI_FONT_MANAGER_H
#define UI_FONT_MANAGER_H

#include <Arduino.h>
#include <ArduinoJson.h>
#include <lvgl.h>
#include <vector>

#pragma pack(push, 1)
struct DynamicGlyphDsc {
    uint32_t unicode;   // 4 bytes
    uint16_t adv_w;     // 2 bytes
    uint8_t  box_w;     // 1 byte
    uint8_t  box_h;     // 1 byte
    int8_t   ofs_x;     // 1 byte
    int8_t   ofs_y;     // 1 byte
    uint32_t bmp_idx;   // 4 bytes
};
#pragma pack(pop)

struct DynamicFontInfo {
    String name;
    DynamicGlyphDsc* glyphs;
    size_t glyph_count;
    uint8_t* bitmap_data;
    size_t bitmap_size;
    uint8_t bpp;
    lv_font_t font;
};

bool UIFont_LoadFonts(const JsonArrayConst& fonts_arr);
void UIFont_CleanFonts();
const lv_font_t* UIFont_GetByName(const char* font_name);

#endif // UI_FONT_MANAGER_H
