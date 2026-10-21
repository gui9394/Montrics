#include "ui.h"
#include "display_hal.h"
#include <lvgl.h>
#include <vector>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Ícone oficial da tela inicial
LV_IMG_DECLARE(montrics_large);

enum ExprOp {
    OP_DIRECT_VALUE, // Consome valor original da chave
    OP_TRUTHY,       // Verdadeiro se != 0 ou true
    OP_NOT,          // "!key" (verdadeiro se == 0 ou false)
    OP_GT,           // "key > val"
    OP_LT,           // "key < val"
    OP_GTE,          // "key >= val"
    OP_LTE           // "key <= val"
};

struct DynamicExpr {
    String key;
    ExprOp op = OP_DIRECT_VALUE;
    float threshold = 0.0f;
    bool is_logical = false;
};

enum WidgetType {
    WIDGET_LABEL = 1,
    WIDGET_CHART_SERIES,
    WIDGET_BAR,
    WIDGET_BOOLEAN_BOX
};

struct DynamicBinding {
    DynamicExpr expr;
    WidgetType type;
    lv_obj_t* obj;
    String format;
    lv_chart_series_t* series;
    int chart_index;
};

struct VisibilityBinding {
    DynamicExpr condition;
    lv_obj_t* obj;             // Widget lv_obj_t* (ou nullptr se for série)
    lv_chart_series_t* series; // Série (ou nullptr se for widget)
    lv_obj_t* chart_obj;       // Chart dono da série
    bool current_hidden;       // Estado atual de ocultação no LVGL
};

struct ChartScaleTracker {
    lv_obj_t* chart_obj;
    int points;
    bool auto_scale;
    int y_min;
    int y_max;
    std::vector<int> history;
};

static std::vector<DynamicBinding> g_bindings;
static std::vector<VisibilityBinding> g_visibility_bindings;
static std::vector<ChartScaleTracker> g_charts;
static bool g_has_layout = false;
static JsonDocument g_cached_layout;
static bool g_has_cached_layout = false;

struct DynamicIcon {
    lv_img_dsc_t* dsc;
    uint8_t* data;
};

static std::vector<DynamicIcon> g_dynamic_icons;

static void UI_CleanDynamicIcons() {
    for (auto& item : g_dynamic_icons) {
        if (item.data) {
            free(item.data);
            item.data = nullptr;
        }
        if (item.dsc) {
            free(item.dsc);
            item.dsc = nullptr;
        }
    }
    g_dynamic_icons.clear();
}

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

static void UI_CleanDynamicFonts() {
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

// Busca exclusiva de fontes dinâmicas do layout (fontes da tela inicial não são permitidas)
const lv_font_t* UI_GetFontByName(const char* font_name) {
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

    return nullptr;
}

static lv_color_t parse_hex_color(const char* hex_str, lv_color_t default_color = lv_color_white()) {
    if (!hex_str || strlen(hex_str) == 0) return default_color;
    const char* ptr = hex_str;
    if (ptr[0] == '#') ptr++;
    else if (ptr[0] == '0' && (ptr[1] == 'x' || ptr[1] == 'X')) ptr += 2;
    uint32_t val = strtoul(ptr, NULL, 16);
    return lv_color_hex(val);
}

static lv_align_t parse_align(const char* align_str, lv_align_t default_align = LV_ALIGN_TOP_LEFT) {
    if (!align_str) return default_align;
    if (strcasecmp(align_str, "top_left") == 0) return LV_ALIGN_TOP_LEFT;
    if (strcasecmp(align_str, "top_mid") == 0 || strcasecmp(align_str, "top_center") == 0) return LV_ALIGN_TOP_MID;
    if (strcasecmp(align_str, "top_right") == 0) return LV_ALIGN_TOP_RIGHT;
    if (strcasecmp(align_str, "bottom_left") == 0) return LV_ALIGN_BOTTOM_LEFT;
    if (strcasecmp(align_str, "bottom_mid") == 0 || strcasecmp(align_str, "bottom_center") == 0) return LV_ALIGN_BOTTOM_MID;
    if (strcasecmp(align_str, "bottom_right") == 0) return LV_ALIGN_BOTTOM_RIGHT;
    if (strcasecmp(align_str, "left_mid") == 0) return LV_ALIGN_LEFT_MID;
    if (strcasecmp(align_str, "right_mid") == 0) return LV_ALIGN_RIGHT_MID;
    if (strcasecmp(align_str, "center") == 0) return LV_ALIGN_CENTER;
    return default_align;
}

static lv_text_align_t parse_text_align(const char* align_str, lv_text_align_t default_align = LV_TEXT_ALIGN_LEFT) {
    if (!align_str) return default_align;
    if (strcasecmp(align_str, "center") == 0) return LV_TEXT_ALIGN_CENTER;
    if (strcasecmp(align_str, "right") == 0) return LV_TEXT_ALIGN_RIGHT;
    if (strcasecmp(align_str, "left") == 0) return LV_TEXT_ALIGN_LEFT;
    return default_align;
}

static uint8_t parse_color_format(const char* cf_str) {
    if (!cf_str) return LV_IMG_CF_ALPHA_8BIT;
    if (strcasecmp(cf_str, "alpha_1bit") == 0 || strcasecmp(cf_str, "1bit") == 0 || strcasecmp(cf_str, "alpha1") == 0) {
        return LV_IMG_CF_ALPHA_1BIT;
    }
    if (strcasecmp(cf_str, "alpha_8bit") == 0 || strcasecmp(cf_str, "8bit") == 0 || strcasecmp(cf_str, "alpha8") == 0 || strcasecmp(cf_str, "alpha") == 0) {
        return LV_IMG_CF_ALPHA_8BIT;
    }
    if (strcasecmp(cf_str, "true_color_alpha") == 0 || strcasecmp(cf_str, "rgba") == 0 || strcasecmp(cf_str, "rgb565a8") == 0 || strcasecmp(cf_str, "rgba5658") == 0) {
        return LV_IMG_CF_TRUE_COLOR_ALPHA;
    }
    if (strcasecmp(cf_str, "true_color") == 0 || strcasecmp(cf_str, "rgb565") == 0 || strcasecmp(cf_str, "rgb") == 0) {
        return LV_IMG_CF_TRUE_COLOR;
    }
    return LV_IMG_CF_ALPHA_8BIT;
}

static DynamicExpr parse_expression(const char* expr_str, bool default_is_condition) {
    DynamicExpr expr;
    if (!expr_str || strlen(expr_str) == 0) return expr;

    String s = String(expr_str);
    s.trim();

    // 1. Negação: !key
    if (s.startsWith("!")) {
        expr.op = OP_NOT;
        expr.key = s.substring(1);
        expr.key.trim();
        expr.is_logical = true;
        return expr;
    }

    // 2. Comparações >= e <=
    int gte_idx = s.indexOf(">=");
    if (gte_idx >= 0) {
        expr.op = OP_GTE;
        expr.key = s.substring(0, gte_idx);
        expr.key.trim();
        String thresh_str = s.substring(gte_idx + 2);
        thresh_str.trim();
        expr.threshold = thresh_str.toFloat();
        expr.is_logical = true;
        return expr;
    }

    int lte_idx = s.indexOf("<=");
    if (lte_idx >= 0) {
        expr.op = OP_LTE;
        expr.key = s.substring(0, lte_idx);
        expr.key.trim();
        String thresh_str = s.substring(lte_idx + 2);
        thresh_str.trim();
        expr.threshold = thresh_str.toFloat();
        expr.is_logical = true;
        return expr;
    }

    // 3. Comparações > e <
    int gt_idx = s.indexOf('>');
    if (gt_idx >= 0) {
        expr.op = OP_GT;
        expr.key = s.substring(0, gt_idx);
        expr.key.trim();
        String thresh_str = s.substring(gt_idx + 1);
        thresh_str.trim();
        expr.threshold = thresh_str.toFloat();
        expr.is_logical = true;
        return expr;
    }

    int lt_idx = s.indexOf('<');
    if (lt_idx >= 0) {
        expr.op = OP_LT;
        expr.key = s.substring(0, lt_idx);
        expr.key.trim();
        String thresh_str = s.substring(lt_idx + 1);
        thresh_str.trim();
        expr.threshold = thresh_str.toFloat();
        expr.is_logical = true;
        return expr;
    }

    // 4. Sem operadores lógicos explícitos
    expr.key = s;
    if (default_is_condition) {
        expr.op = OP_TRUTHY;
        expr.is_logical = true;
    } else {
        expr.op = OP_DIRECT_VALUE;
        expr.is_logical = false;
    }
    return expr;
}

static bool evaluate_bool(const DynamicExpr& expr, const JsonDocument& doc) {
    if (doc[expr.key].isNull()) return true;

    JsonVariantConst val = doc[expr.key];

    if (val.is<bool>()) {
        bool b = val.as<bool>();
        switch (expr.op) {
            case OP_NOT: return !b;
            case OP_TRUTHY:
            case OP_DIRECT_VALUE: return b;
            case OP_GT: return (b ? 1.0f : 0.0f) > expr.threshold;
            case OP_LT: return (b ? 1.0f : 0.0f) < expr.threshold;
            case OP_GTE: return (b ? 1.0f : 0.0f) >= expr.threshold;
            case OP_LTE: return (b ? 1.0f : 0.0f) <= expr.threshold;
            default: return b;
        }
    }

    float num_val = val.as<float>();
    switch (expr.op) {
        case OP_TRUTHY: return num_val != 0.0f;
        case OP_NOT: return num_val == 0.0f;
        case OP_GT: return num_val > expr.threshold;
        case OP_LT: return num_val < expr.threshold;
        case OP_GTE: return num_val >= expr.threshold;
        case OP_LTE: return num_val <= expr.threshold;
        case OP_DIRECT_VALUE: return num_val != 0.0f;
        default: return true;
    }
}

static void register_widget_condition(lv_obj_t* obj, const JsonObjectConst& w) {
    if (!w["condition"].isNull()) {
        const char* cond_str = w["condition"].as<const char*>();
        DynamicExpr cond = parse_expression(cond_str, true);
        if (cond.key.length() > 0) {
            VisibilityBinding vb;
            vb.condition = cond;
            vb.obj = obj;
            vb.series = nullptr;
            vb.chart_obj = nullptr;
            vb.current_hidden = false;
            g_visibility_bindings.push_back(vb);
        }
    }
}

void UI_Init() {
    UI_CleanDynamicIcons();
    UI_CleanDynamicFonts();

    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);
    lv_obj_set_style_bg_color(scr, lv_color_black(), 0);
    lv_obj_set_style_bg_opa(scr, LV_OPA_COVER, 0);

    // Ícone oficial Montrics Telemetry Wave (84x84) Suave em Branco
    lv_obj_t* icon = lv_img_create(scr);
    lv_img_set_src(icon, &montrics_large);
    lv_obj_set_style_img_recolor(icon, lv_color_white(), 0); // Branco
    lv_obj_set_style_img_recolor_opa(icon, LV_OPA_COVER, 0);
    lv_obj_align(icon, LV_ALIGN_CENTER, 0, -24);

    // Título Principal "Montrics"
    lv_obj_t* title = lv_label_create(scr);
    lv_label_set_text(title, "Montrics");
    lv_obj_set_style_text_font(title, &lv_font_montserrat_20, 0);
    lv_obj_set_style_text_color(title, lv_color_white(), 0);
    lv_obj_align(title, LV_ALIGN_CENTER, 0, 30);

    // Rodapé Esquerdo: "ESP32-2432S028"
    lv_obj_t* foot_left = lv_label_create(scr);
    lv_label_set_text(foot_left, "ESP32-2432S028");
    lv_obj_set_style_text_font(foot_left, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(foot_left, lv_color_hex(0x555C68), 0);
    lv_obj_align(foot_left, LV_ALIGN_BOTTOM_LEFT, 16, -10);

    // Rodapé Direito: "115200 bps"
    lv_obj_t* foot_right = lv_label_create(scr);
    lv_label_set_text(foot_right, "115200 bps");
    lv_obj_set_style_text_font(foot_right, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(foot_right, lv_color_hex(0x555C68), 0);
    lv_obj_align(foot_right, LV_ALIGN_BOTTOM_RIGHT, -16, -10);

    g_bindings.clear();
    g_visibility_bindings.clear();
    g_charts.clear();
    g_has_layout = false;

    // Garante backlight ligado para exibir a tela
    DisplayHAL_SetBacklight(true);
}

bool UI_HasLayout() {
    return g_has_layout;
}

void UI_SetConnected(bool connected) {
    if (!connected) {
        // Ao perder conexão/parar de receber dados, volta a exibir a tela de espera
        UI_Init();
    } else {
        DisplayHAL_SetBacklight(true);
    }
}

bool UI_RestoreLayout() {
    if (g_has_cached_layout) {
        return UI_LoadLayout(g_cached_layout);
    }
    return false;
}

bool UI_LoadLayout(const JsonDocument& doc) {
    if (&doc != &g_cached_layout) {
        g_cached_layout = doc;
        g_has_cached_layout = true;
    }

    UI_CleanDynamicIcons();
    UI_CleanDynamicFonts();

    // Carrega fontes dinâmicas antes de instanciar os widgets
    JsonArrayConst fonts_arr = doc["fonts"].as<JsonArrayConst>();
    if (!fonts_arr.isNull()) {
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

                    if (glyphs_buf && bmp_buf) {
                        memcpy(glyphs_buf, dsc_bin.data(), dsc_bin.size());
                        memcpy(bmp_buf, bmp_bin.data(), bmp_bin.size());

                        DynamicFontInfo* info = new DynamicFontInfo();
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
                    }
                }
            }
        }
    }

    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);

    g_bindings.clear();
    g_visibility_bindings.clear();
    g_charts.clear();

    const char* bg = doc["screen"]["bg_color"] | doc["bg_color"] | "#000000";
    lv_obj_set_style_bg_color(scr, parse_hex_color(bg, lv_color_black()), 0);
    lv_obj_set_style_bg_opa(scr, LV_OPA_COVER, 0);

    JsonArrayConst widgets = doc["widgets"].as<JsonArrayConst>();
    if (widgets.isNull()) {
        return false;
    }

    for (JsonObjectConst w : widgets) {
        const char* type_str = w["type"] | "label";
        int x = w["x"] | 0;
        int y = w["y"] | 0;
        int width = w["w"] | w["width"] | LV_SIZE_CONTENT;
        int height = w["h"] | w["height"] | LV_SIZE_CONTENT;
        const char* align_str = w["align"] | "top_left";
        lv_align_t align = parse_align(align_str);

        if (strcasecmp(type_str, "label") == 0) {
            lv_obj_t* lbl = lv_label_create(scr);
            const char* font_name = w["font"] | "montserrat_14";
            lv_obj_set_style_text_font(lbl, UI_GetFontByName(font_name), 0);

            const char* color_str = w["color"] | "#FFFFFF";
            lv_obj_set_style_text_color(lbl, parse_hex_color(color_str, lv_color_white()), 0);

            const char* text_align_str = w["text_align"] | "left";
            lv_obj_set_style_text_align(lbl, parse_text_align(text_align_str), 0);

            const char* initial_text = w["text"] | "";
            lv_label_set_text(lbl, initial_text);

            if (width != LV_SIZE_CONTENT) {
                lv_obj_set_width(lbl, width);
            }

            lv_obj_align(lbl, align, x, y);

            register_widget_condition(lbl, w);

            if (!w["value"].isNull()) {
                DynamicBinding bind;
                bind.expr = parse_expression(w["value"].as<const char*>(), false);
                bind.type = WIDGET_LABEL;
                bind.obj = lbl;
                bind.format = w["format"] | "";
                bind.series = nullptr;
                bind.chart_index = -1;
                g_bindings.push_back(bind);
            }
        }
        else if (strcasecmp(type_str, "image") == 0) {
            lv_obj_t* img = lv_img_create(scr);
            const lv_img_dsc_t* icon_dsc = nullptr;

            // 1. Dados dinâmicos binários enviados pelo host (Opção 1)
            if (w["data"].is<ArduinoJson::MsgPackBinary>()) {
                ArduinoJson::MsgPackBinary bin = w["data"].as<ArduinoJson::MsgPackBinary>();
                if (bin.data() && bin.size() > 0) {
                    int w_px = w["w"] | w["width"] | 0;
                    int h_px = w["h"] | w["height"] | 0;

                    uint8_t cf = LV_IMG_CF_ALPHA_8BIT;
                    if (w["cf"].is<int>()) {
                        cf = (uint8_t)w["cf"].as<int>();
                    } else if (w["cf"].is<const char*>()) {
                        cf = parse_color_format(w["cf"].as<const char*>());
                    }

                    if (w_px > 0 && h_px > 0) {
                        uint8_t* pixel_buf = (uint8_t*)malloc(bin.size());
                        if (pixel_buf) {
                            memcpy(pixel_buf, bin.data(), bin.size());
                            lv_img_dsc_t* dsc = (lv_img_dsc_t*)malloc(sizeof(lv_img_dsc_t));
                            if (dsc) {
                                memset(dsc, 0, sizeof(lv_img_dsc_t));
                                dsc->header.cf = cf;
                                dsc->header.always_zero = 0;
                                dsc->header.reserved = 0;
                                dsc->header.w = (uint32_t)w_px;
                                dsc->header.h = (uint32_t)h_px;
                                dsc->data_size = (uint32_t)bin.size();
                                dsc->data = pixel_buf;

                                icon_dsc = dsc;
                                g_dynamic_icons.push_back({dsc, pixel_buf});
                            } else {
                                free(pixel_buf);
                            }
                        }
                    }
                }
            }

            if (icon_dsc) {
                lv_img_set_src(img, icon_dsc);
            }

            if (!w["color"].isNull()) {
                lv_color_t c = parse_hex_color(w["color"].as<const char*>());
                lv_obj_set_style_img_recolor(img, c, 0);
                lv_obj_set_style_img_recolor_opa(img, LV_OPA_COVER, 0);
            } else if (icon_dsc && (icon_dsc->header.cf == LV_IMG_CF_ALPHA_1BIT || icon_dsc->header.cf == LV_IMG_CF_ALPHA_8BIT)) {
                // Máscaras alfa sem cor definida: padrão branco para exibição
                lv_obj_set_style_img_recolor(img, lv_color_white(), 0);
                lv_obj_set_style_img_recolor_opa(img, LV_OPA_COVER, 0);
            }

            lv_obj_align(img, align, x, y);

            register_widget_condition(img, w);
        }
        else if (strcasecmp(type_str, "chart") == 0) {
            lv_obj_t* chart = lv_chart_create(scr);
            int cw = (width == LV_SIZE_CONTENT) ? 212 : width;
            int ch = (height == LV_SIZE_CONTENT) ? 94 : height;
            lv_obj_set_size(chart, cw, ch);
            lv_obj_align(chart, align, x, y);

            lv_obj_set_style_bg_opa(chart, LV_OPA_TRANSP, 0);
            lv_obj_set_style_border_width(chart, 0, 0);
            lv_obj_set_style_pad_all(chart, 0, 0);
            lv_chart_set_div_line_count(chart, 0, 0);
            lv_obj_set_style_pad_left(chart, 0, LV_PART_MAIN);
            lv_obj_set_style_pad_right(chart, 0, LV_PART_MAIN);
            lv_obj_set_style_pad_top(chart, 0, LV_PART_MAIN);
            lv_obj_set_style_pad_bottom(chart, 0, LV_PART_MAIN);

            lv_chart_set_type(chart, LV_CHART_TYPE_LINE);
            lv_obj_set_style_bg_opa(chart, LV_OPA_50, LV_PART_ITEMS);
            lv_obj_set_style_size(chart, 0, LV_PART_INDICATOR);

            int pts = w["points"] | 30;
            lv_chart_set_point_count(chart, pts);

            int y_min = w["y_min"] | 0;
            int y_max = w["y_max"] | 144;
            bool auto_scale = w["auto_scale"] | true;
            lv_chart_set_range(chart, LV_CHART_AXIS_PRIMARY_Y, y_min, y_max);

            ChartScaleTracker ct;
            ct.chart_obj = chart;
            ct.points = pts;
            ct.auto_scale = auto_scale;
            ct.y_min = y_min;
            ct.y_max = y_max;
            int chart_idx = (int)g_charts.size();
            g_charts.push_back(ct);

            register_widget_condition(chart, w);

            if (!w["series"].isNull()) {
                JsonArrayConst series_arr = w["series"].as<JsonArrayConst>();
                for (JsonObjectConst s : series_arr) {
                    const char* s_color_str = s["color"] | "#00E676";
                    lv_color_t s_color = parse_hex_color(s_color_str, lv_color_hex(0x00E676));
                    lv_chart_series_t* ser = lv_chart_add_series(chart, s_color, LV_CHART_AXIS_PRIMARY_Y);

                    // condition da série
                    if (!s["condition"].isNull()) {
                        const char* s_cond_str = s["condition"].as<const char*>();
                        DynamicExpr s_cond = parse_expression(s_cond_str, true);
                        if (s_cond.key.length() > 0) {
                            VisibilityBinding vb;
                            vb.condition = s_cond;
                            vb.obj = nullptr;
                            vb.series = ser;
                            vb.chart_obj = chart;
                            vb.current_hidden = false;
                            g_visibility_bindings.push_back(vb);
                        }
                    }

                    // value da série
                    if (!s["value"].isNull()) {
                        DynamicBinding bind;
                        bind.expr = parse_expression(s["value"].as<const char*>(), false);
                        bind.type = WIDGET_CHART_SERIES;
                        bind.obj = chart;
                        bind.format = "";
                        bind.series = ser;
                        bind.chart_index = chart_idx;
                        g_bindings.push_back(bind);
                    }
                }
            }
        }
        else if (strcasecmp(type_str, "box") == 0 || strcasecmp(type_str, "dot") == 0 || strcasecmp(type_str, "rect") == 0) {
            lv_obj_t* box = lv_obj_create(scr);
            lv_obj_remove_style_all(box);
            int bw = (width == LV_SIZE_CONTENT) ? 6 : width;
            int bh = (height == LV_SIZE_CONTENT) ? 6 : height;
            lv_obj_set_size(box, bw, bh);

            const char* bg_color_str = w["color"] | w["bg_color"] | "#FFFFFF";
            lv_obj_set_style_bg_color(box, parse_hex_color(bg_color_str, lv_color_white()), 0);
            lv_obj_set_style_bg_opa(box, LV_OPA_COVER, 0);

            const char* radius_str = w["radius"] | "";
            if (strcasecmp(radius_str, "circle") == 0) {
                lv_obj_set_style_radius(box, LV_RADIUS_CIRCLE, 0);
            } else if (w["radius"].is<int>()) {
                lv_obj_set_style_radius(box, w["radius"].as<int>(), 0);
            }

            lv_obj_align(box, align, x, y);

            register_widget_condition(box, w);

            if (!w["value"].isNull()) {
                DynamicBinding bind;
                bind.expr = parse_expression(w["value"].as<const char*>(), false);
                bind.type = WIDGET_BOOLEAN_BOX;
                bind.obj = box;
                bind.format = "";
                bind.series = nullptr;
                bind.chart_index = -1;
                g_bindings.push_back(bind);
            }
        }
        else if (strcasecmp(type_str, "bar") == 0) {
            lv_obj_t* bar = lv_bar_create(scr);
            int bw = (width == LV_SIZE_CONTENT) ? 100 : width;
            int bh = (height == LV_SIZE_CONTENT) ? 12 : height;
            lv_obj_set_size(bar, bw, bh);

            int b_min = w["min"] | 0;
            int b_max = w["max"] | 100;
            lv_bar_set_range(bar, b_min, b_max);

            if (!w["color"].isNull()) {
                lv_obj_set_style_bg_color(bar, parse_hex_color(w["color"].as<const char*>()), LV_PART_INDICATOR);
            }
            if (!w["bg_color"].isNull()) {
                lv_obj_set_style_bg_color(bar, parse_hex_color(w["bg_color"].as<const char*>()), LV_PART_MAIN);
            }

            lv_obj_align(bar, align, x, y);

            register_widget_condition(bar, w);

            if (!w["value"].isNull()) {
                DynamicBinding bind;
                bind.expr = parse_expression(w["value"].as<const char*>(), false);
                bind.type = WIDGET_BAR;
                bind.obj = bar;
                bind.format = "";
                bind.series = nullptr;
                bind.chart_index = -1;
                g_bindings.push_back(bind);
            }
        }
    }

    g_has_layout = true;
    DisplayHAL_SetBacklight(true);
    return true;
}

static void format_label_bool(bool b, const String& format, char* out, size_t max_len) {
    const char* val_str = b ? "ON" : "OFF";

    if (format.length() == 0) {
        snprintf(out, max_len, "%s", val_str);
        return;
    }

    int val_idx = format.indexOf("{val}");
    if (val_idx >= 0) {
        String res = format;
        res.replace("{val}", val_str);
        snprintf(out, max_len, "%s", res.c_str());
        return;
    }

    if (format.indexOf("%d") >= 0 || format.indexOf("%i") >= 0) {
        snprintf(out, max_len, format.c_str(), b ? 1 : 0);
        return;
    }

    if (format.indexOf("%s") >= 0) {
        snprintf(out, max_len, format.c_str(), val_str);
        return;
    }

    snprintf(out, max_len, "%s", val_str);
}

static void format_label_value(const JsonVariantConst& v, const String& format, char* out, size_t max_len) {
    char val_str[32];

    if (v.is<int>()) {
        snprintf(val_str, sizeof(val_str), "%d", v.as<int>());
    } else if (v.is<float>()) {
        float f = v.as<float>();
        if (f == (int)f) {
            snprintf(val_str, sizeof(val_str), "%d", (int)f);
        } else {
            snprintf(val_str, sizeof(val_str), "%.1f", f);
        }
    } else if (v.is<const char*>()) {
        snprintf(val_str, sizeof(val_str), "%s", v.as<const char*>());
    } else if (v.is<bool>()) {
        snprintf(val_str, sizeof(val_str), "%s", v.as<bool>() ? "ON" : "OFF");
    } else {
        snprintf(val_str, sizeof(val_str), "%s", v.as<String>().c_str());
    }

    if (format.length() == 0) {
        snprintf(out, max_len, "%s", val_str);
        return;
    }

    // Suporte a substituição de macro "{val}"
    int val_idx = format.indexOf("{val}");
    if (val_idx >= 0) {
        String res = format;
        res.replace("{val}", val_str);
        snprintf(out, max_len, "%s", res.c_str());
        return;
    }

    // Suporte a especificação no estilo printf: %d, %.1f, %s
    if (format.indexOf('%') >= 0) {
        if (format.indexOf("%d") >= 0 || format.indexOf("%i") >= 0) {
            snprintf(out, max_len, format.c_str(), v.as<int>());
            return;
        } else if (format.indexOf("%f") >= 0 || format.indexOf("%.") >= 0) {
            snprintf(out, max_len, format.c_str(), v.as<float>());
            return;
        } else if (format.indexOf("%s") >= 0) {
            snprintf(out, max_len, format.c_str(), val_str);
            return;
        }
    }

    // Fallback: concatenação simples
    snprintf(out, max_len, "%s", val_str);
}

void UI_UpdateData(const JsonDocument& doc) {
    if (!g_has_layout) return;

    DisplayHAL_SetBacklight(true);

    // 1. Atualiza visibilidade com base em condition
    for (auto& vb : g_visibility_bindings) {
        if (doc[vb.condition.key].isNull()) continue;

        bool is_visible = evaluate_bool(vb.condition, doc);
        bool should_hide = !is_visible;

        if (should_hide != vb.current_hidden) {
            vb.current_hidden = should_hide;
            if (vb.series != nullptr && vb.chart_obj != nullptr) {
                lv_chart_hide_series(vb.chart_obj, vb.series, should_hide);
            } else if (vb.obj != nullptr) {
                if (should_hide) {
                    lv_obj_add_flag(vb.obj, LV_OBJ_FLAG_HIDDEN);
                } else {
                    lv_obj_clear_flag(vb.obj, LV_OBJ_FLAG_HIDDEN);
                }
            }
        }
    }

    // 2. Atualiza valores dos widgets com base em value
    for (const auto& bind : g_bindings) {
        if (doc[bind.expr.key].isNull()) continue;

        JsonVariantConst val = doc[bind.expr.key];

        if (bind.type == WIDGET_LABEL) {
            char text_buffer[64];
            if (bind.expr.is_logical) {
                bool b = evaluate_bool(bind.expr, doc);
                format_label_bool(b, bind.format, text_buffer, sizeof(text_buffer));
            } else {
                format_label_value(val, bind.format, text_buffer, sizeof(text_buffer));
            }
            lv_label_set_text(bind.obj, text_buffer);
        }
        else if (bind.type == WIDGET_CHART_SERIES && bind.series != nullptr) {
            int num_val = 0;
            if (bind.expr.is_logical) {
                num_val = evaluate_bool(bind.expr, doc) ? 1 : 0;
            } else {
                num_val = val.as<int>();
            }
            lv_chart_set_next_value(bind.obj, bind.series, num_val);

            bool series_hidden = (bind.series->hidden != 0);

            if (!series_hidden && bind.chart_index >= 0 && bind.chart_index < (int)g_charts.size()) {
                ChartScaleTracker& ct = g_charts[bind.chart_index];
                if (ct.auto_scale) {
                    if (num_val > 0) {
                        ct.history.push_back(num_val);
                        if ((int)ct.history.size() > ct.points * 2) {
                            ct.history.erase(ct.history.begin());
                        }

                        int current_max = ct.y_max;
                        for (int h_val : ct.history) {
                            if (h_val > current_max) current_max = h_val;
                        }
                        int scaled_max = ((current_max + 19) / 20) * 20; // Arredonda para múltiplo de 20
                        if (scaled_max < 60) scaled_max = 60;
                        lv_chart_set_range(ct.chart_obj, LV_CHART_AXIS_PRIMARY_Y, ct.y_min, scaled_max);
                    }
                }
            }
        }
        else if (bind.type == WIDGET_BAR) {
            int num_val = 0;
            if (bind.expr.is_logical) {
                num_val = evaluate_bool(bind.expr, doc) ? 100 : 0;
            } else {
                num_val = val.as<int>();
            }
            lv_bar_set_value(bind.obj, num_val, LV_ANIM_OFF);
        }
        else if (bind.type == WIDGET_BOOLEAN_BOX) {
            bool is_active = false;
            if (bind.expr.is_logical) {
                is_active = evaluate_bool(bind.expr, doc);
            } else {
                is_active = val.as<bool>();
            }
            lv_obj_set_style_bg_opa(bind.obj, is_active ? LV_OPA_COVER : LV_OPA_20, 0);
        }
    }
}
