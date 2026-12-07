#include "ui/ui_font_manager.h"
#include <new>
#include <string.h>
#include <stdlib.h>

static std::vector<DynamicFontInfo*> g_dynamic_fonts;

static bool dynamic_font_get_glyph_dsc(const lv_font_t* font, lv_font_glyph_dsc_t* dsc_out, uint32_t letter, uint32_t letter_next) {
    if (!font || !font->dsc) return false;
    const DynamicFontInfo* info = (const DynamicFontInfo*)font->dsc;
    if (!info->glyphs || info->glyph_count == 0) return false;

    int left = 0;
    int right = (int)info->glyph_count - 1;
    while (left <= right) {
        int mid = left + (right - left) / 2;
        if (info->glyphs[mid].unicode == letter) {
            const DynamicGlyphDsc& g = info->glyphs[mid];
            dsc_out->adv_w = g.adv_w;
            dsc_out->box_w = g.box_w;
            dsc_out->box_h = g.box_h;
            dsc_out->ofs_x = g.ofs_x;
            dsc_out->ofs_y = g.ofs_y;
            dsc_out->bpp = info->bpp;
            dsc_out->is_placeholder = false;
            return true;
        }
        if (info->glyphs[mid].unicode < letter) {
            left = mid + 1;
        } else {
            right = mid - 1;
        }
    }
    return false;
}

static const uint8_t* dynamic_font_get_glyph_bitmap(const lv_font_t* font, uint32_t letter) {
    if (!font || !font->dsc) return nullptr;
    const DynamicFontInfo* info = (const DynamicFontInfo*)font->dsc;
    if (!info->glyphs || info->glyph_count == 0 || !info->bitmap_data) return nullptr;

    int left = 0;
    int right = (int)info->glyph_count - 1;
    while (left <= right) {
        int mid = left + (right - left) / 2;
        if (info->glyphs[mid].unicode == letter) {
            uint32_t idx = info->glyphs[mid].bmp_idx;
            if (idx < info->bitmap_size) {
                return &info->bitmap_data[idx];
            }
            return nullptr;
        }
        if (info->glyphs[mid].unicode < letter) {
            left = mid + 1;
        } else {
            right = mid - 1;
        }
    }
    return nullptr;
}

void UIFont_CleanFonts() {
    for (auto* item : g_dynamic_fonts) {
        if (!item) continue;
        if (item->glyphs) {
            free(item->glyphs);
            item->glyphs = nullptr;
        }
        if (item->bitmap_data) {
            free(item->bitmap_data);
            item->bitmap_data = nullptr;
        }
        delete item;
    }
    g_dynamic_fonts.clear();
}

bool UIFont_LoadFonts(const JsonArrayConst& fonts_arr) {
    UIFont_CleanFonts();

    if (fonts_arr.isNull()) return true;

    for (JsonObjectConst f : fonts_arr) {
        const char* font_id = f["id"] | f["name"] | "";
        if (strlen(font_id) == 0) continue;

        if (f["dsc"].is<ArduinoJson::MsgPackBinary>() && f["bitmaps"].is<ArduinoJson::MsgPackBinary>()) {
            ArduinoJson::MsgPackBinary dsc_bin = f["dsc"].as<ArduinoJson::MsgPackBinary>();
            ArduinoJson::MsgPackBinary bmp_bin = f["bitmaps"].as<ArduinoJson::MsgPackBinary>();

            if (dsc_bin.size() >= sizeof(DynamicGlyphDsc) && bmp_bin.size() > 0) {
                size_t count = dsc_bin.size() / sizeof(DynamicGlyphDsc);
                DynamicGlyphDsc* glyphs_buf = (DynamicGlyphDsc*)malloc(dsc_bin.size());
                uint8_t* bmp_buf = (uint8_t*)malloc(bmp_bin.size());
                DynamicFontInfo* info = (glyphs_buf && bmp_buf) ? new (std::nothrow) DynamicFontInfo() : nullptr;

                if (glyphs_buf && bmp_buf && info) {
                    memcpy(glyphs_buf, dsc_bin.data(), dsc_bin.size());
                    memcpy(bmp_buf, bmp_bin.data(), bmp_bin.size());

                    info->name = String(font_id);
                    info->glyphs = glyphs_buf;
                    info->glyph_count = count;
                    info->bitmap_data = bmp_buf;
                    info->bitmap_size = bmp_bin.size();
                    info->bpp = f["bpp"] | 4;

                    memset(&info->font, 0, sizeof(lv_font_t));
                    info->font.get_glyph_dsc = dynamic_font_get_glyph_dsc;
                    info->font.get_glyph_bitmap = dynamic_font_get_glyph_bitmap;
                    info->font.line_height = f["line_height"] | 16;
                    info->font.base_line = f["base_line"] | 4;
                    info->font.dsc = info;
                    info->font.fallback = nullptr;

                    g_dynamic_fonts.push_back(info);
                } else {
                    if (glyphs_buf) free(glyphs_buf);
                    if (bmp_buf) free(bmp_buf);
                    if (info) delete info;
                    UIFont_CleanFonts();
                    return false;
                }
            }
        }
    }

    return true;
}

const lv_font_t* UIFont_GetByName(const char* font_name) {
    if (font_name && strlen(font_name) > 0) {
        // Bloqueia expressamente qualquer menção a fontes da tela inicial
        if (strcasecmp(font_name, "montserrat_10") != 0 &&
            strcasecmp(font_name, "montserrat_20") != 0 &&
            strncasecmp(font_name, "montserrat_", 11) != 0 &&
            strncasecmp(font_name, "unscii_", 7) != 0) {
            for (const auto* df : g_dynamic_fonts) {
                if (df && strcasecmp(df->name.c_str(), font_name) == 0) {
                    return &df->font;
                }
            }
        }
    }

    // Se a fonte não foi encontrada ou tentou usar uma fonte bloqueada da tela inicial,
    // utiliza a primeira fonte dinâmica carregada pelo layout como substituta
    if (!g_dynamic_fonts.empty() && g_dynamic_fonts[0]) {
        return &g_dynamic_fonts[0]->font;
    }

    return &lv_font_montserrat_10;
}
