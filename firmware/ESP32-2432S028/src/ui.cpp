#include "ui.h"
#include "display_hal.h"
#include <lvgl.h>
#include <vector>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Ícones nativos declarados
LV_IMG_DECLARE(cpu);
LV_IMG_DECLARE(gpu);
LV_IMG_DECLARE(framerate);
LV_IMG_DECLARE(frametime);

enum WidgetType {
    WIDGET_LABEL = 1,
    WIDGET_CHART_SERIES,
    WIDGET_BAR,
    WIDGET_BOOLEAN_BOX
};

struct DynamicBinding {
    String bind_key;
    WidgetType type;
    lv_obj_t* obj;
    String format;
    lv_chart_series_t* series;
    int chart_index;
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
static std::vector<ChartScaleTracker> g_charts;
static bool g_has_layout = false;

// Busca de fontes compiladas (Opção B)
const lv_font_t* UI_GetFontByName(const char* font_name) {
    if (!font_name || strlen(font_name) == 0) return &lv_font_montserrat_14;

    #if LV_FONT_MONTSERRAT_10
    if (strcmp(font_name, "montserrat_10") == 0) return &lv_font_montserrat_10;
    #endif
    #if LV_FONT_MONTSERRAT_12
    if (strcmp(font_name, "montserrat_12") == 0) return &lv_font_montserrat_12;
    #endif
    #if LV_FONT_MONTSERRAT_14
    if (strcmp(font_name, "montserrat_14") == 0) return &lv_font_montserrat_14;
    #endif
    #if LV_FONT_MONTSERRAT_16
    if (strcmp(font_name, "montserrat_16") == 0) return &lv_font_montserrat_16;
    #endif
    #if LV_FONT_MONTSERRAT_18
    if (strcmp(font_name, "montserrat_18") == 0) return &lv_font_montserrat_18;
    #endif
    #if LV_FONT_MONTSERRAT_20
    if (strcmp(font_name, "montserrat_20") == 0) return &lv_font_montserrat_20;
    #endif
    #if LV_FONT_MONTSERRAT_24
    if (strcmp(font_name, "montserrat_24") == 0) return &lv_font_montserrat_24;
    #endif
    #if LV_FONT_MONTSERRAT_28
    if (strcmp(font_name, "montserrat_28") == 0) return &lv_font_montserrat_28;
    #endif
    #if LV_FONT_MONTSERRAT_32
    if (strcmp(font_name, "montserrat_32") == 0) return &lv_font_montserrat_32;
    #endif
    #if LV_FONT_UNSCII_8
    if (strcmp(font_name, "unscii_8") == 0) return &lv_font_unscii_8;
    #endif
    #if LV_FONT_UNSCII_16
    if (strcmp(font_name, "unscii_16") == 0) return &lv_font_unscii_16;
    #endif

    // Suporte numérico simples como fallback
    int sz = atoi(font_name);
    if (sz == 10) return &lv_font_montserrat_10;
    if (sz == 12) return &lv_font_montserrat_12;
    if (sz == 14) return &lv_font_montserrat_14;
    if (sz == 16) return &lv_font_montserrat_16;
    if (sz == 18) return &lv_font_montserrat_18;
    #if LV_FONT_MONTSERRAT_20
    if (sz == 20) return &lv_font_montserrat_20;
    #endif
    if (sz == 24) return &lv_font_montserrat_24;
    #if LV_FONT_MONTSERRAT_28
    if (sz == 28) return &lv_font_montserrat_28;
    #endif
    if (sz == 32) return &lv_font_montserrat_32;

    return &lv_font_montserrat_14;
}

// Busca de ícones pré-compilados
static const lv_img_dsc_t* UI_GetIconByName(const char* icon_name) {
    if (!icon_name) return nullptr;
    if (strcasecmp(icon_name, "cpu") == 0) return &cpu;
    if (strcasecmp(icon_name, "gpu") == 0) return &gpu;
    if (strcasecmp(icon_name, "framerate") == 0 || strcasecmp(icon_name, "fps") == 0) return &framerate;
    if (strcasecmp(icon_name, "frametime") == 0 || strcasecmp(icon_name, "ft") == 0) return &frametime;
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

void UI_Init() {
    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);
    lv_obj_set_style_bg_color(scr, lv_color_black(), 0);
    lv_obj_set_style_bg_opa(scr, LV_OPA_COVER, 0);

    // Ícone representativo no topo
    lv_obj_t* icon = lv_img_create(scr);
    lv_img_set_src(icon, &cpu);
    lv_obj_set_style_img_recolor(icon, lv_color_hex(0x00E5FF), 0); // Ciano
    lv_obj_set_style_img_recolor_opa(icon, LV_OPA_COVER, 0);
    lv_obj_align(icon, LV_ALIGN_CENTER, 0, -45);

    // Título Principal
    lv_obj_t* title = lv_label_create(scr);
    lv_label_set_text(title, "Montrics");
    lv_obj_set_style_text_font(title, &lv_font_montserrat_24, 0);
    lv_obj_set_style_text_color(title, lv_color_white(), 0);
    lv_obj_align(title, LV_ALIGN_CENTER, 0, -12);

    // Mensagem de Status em Destaque
    lv_obj_t* status = lv_label_create(scr);
    lv_label_set_text(status, "Aguardando conexao...");
    lv_obj_set_style_text_font(status, &lv_font_montserrat_14, 0);
    lv_obj_set_style_text_color(status, lv_color_hex(0x00E676), 0); // Verde suave
    lv_obj_align(status, LV_ALIGN_CENTER, 0, 18);

    // Informações da Porta Serial / Protocolo
    lv_obj_t* info = lv_label_create(scr);
    lv_label_set_text(info, "Serial: 115200 bps | Protocol v2.1");
    lv_obj_set_style_text_font(info, &lv_font_montserrat_12, 0);
    lv_obj_set_style_text_color(info, lv_palette_main(LV_PALETTE_GREY), 0);
    lv_obj_align(info, LV_ALIGN_CENTER, 0, 44);

    g_bindings.clear();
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
        if (!g_has_layout) {
            // Mantém aceso na tela de espera inicial
            DisplayHAL_SetBacklight(true);
        } else {
            // Desliga backlight após desconexão para economia e evitar burn-in
            DisplayHAL_SetBacklight(false);
        }
    } else {
        DisplayHAL_SetBacklight(true);
    }
}

bool UI_LoadLayout(const JsonDocument& doc) {
    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);

    g_bindings.clear();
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

            if (!w["bind"].isNull()) {
                DynamicBinding bind;
                bind.bind_key = w["bind"].as<String>();
                bind.type = WIDGET_LABEL;
                bind.obj = lbl;
                bind.format = w["format"] | "";
                bind.series = nullptr;
                bind.chart_index = -1;
                g_bindings.push_back(bind);
            }
        }
        else if (strcasecmp(type_str, "icon") == 0 || strcasecmp(type_str, "img") == 0) {
            lv_obj_t* img = lv_img_create(scr);
            const char* src_name = w["src"] | "";
            const lv_img_dsc_t* icon_dsc = UI_GetIconByName(src_name);
            if (icon_dsc) {
                lv_img_set_src(img, icon_dsc);
            }
            if (!w["color"].isNull()) {
                lv_color_t c = parse_hex_color(w["color"].as<const char*>());
                lv_obj_set_style_img_recolor(img, c, 0);
                lv_obj_set_style_img_recolor_opa(img, LV_OPA_COVER, 0);
            }
            lv_obj_align(img, align, x, y);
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

            if (!w["series"].isNull()) {
                JsonArrayConst series_arr = w["series"].as<JsonArrayConst>();
                for (JsonObjectConst s : series_arr) {
                    const char* s_color_str = s["color"] | "#00E676";
                    lv_color_t s_color = parse_hex_color(s_color_str, lv_color_hex(0x00E676));
                    lv_chart_series_t* ser = lv_chart_add_series(chart, s_color, LV_CHART_AXIS_PRIMARY_Y);

                    if (!s["bind"].isNull()) {
                        DynamicBinding bind;
                        bind.bind_key = s["bind"].as<String>();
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

            if (!w["bind"].isNull()) {
                DynamicBinding bind;
                bind.bind_key = w["bind"].as<String>();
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

            if (!w["bind"].isNull()) {
                DynamicBinding bind;
                bind.bind_key = w["bind"].as<String>();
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

    for (const auto& bind : g_bindings) {
        if (doc[bind.bind_key].isNull()) continue;

        JsonVariantConst val = doc[bind.bind_key];

        if (bind.type == WIDGET_LABEL) {
            char text_buffer[64];
            format_label_value(val, bind.format, text_buffer, sizeof(text_buffer));
            lv_label_set_text(bind.obj, text_buffer);
        }
        else if (bind.type == WIDGET_CHART_SERIES && bind.series != nullptr) {
            int num_val = val.as<int>();
            lv_chart_set_next_value(bind.obj, bind.series, num_val);

            if (bind.chart_index >= 0 && bind.chart_index < (int)g_charts.size()) {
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
            int num_val = val.as<int>();
            lv_bar_set_value(bind.obj, num_val, LV_ANIM_OFF);
        }
        else if (bind.type == WIDGET_BOOLEAN_BOX) {
            bool is_active = val.as<bool>();
            lv_obj_set_style_bg_opa(bind.obj, is_active ? LV_OPA_COVER : LV_OPA_20, 0);
        }
    }
}
