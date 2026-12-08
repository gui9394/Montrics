#include "ui/ui_widget_factory.h"
#include "ui/ui_font_manager.h"
#include "ui/ui_image_manager.h"
#include "ui/ui_style.h"
#include "ui/ui_binding_manager.h"
#include <lvgl.h>
#include <string.h>

bool UIWidget_BuildLayout(const JsonDocument& doc) {
    // Limpa objetos LVGL e bindings antes de liberar buffers de ícones e fontes
    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);
    lv_obj_clear_flag(scr, LV_OBJ_FLAG_SCROLLABLE);

    UIBinding_Clear();
    UIImage_CleanIcons();
    UIFont_CleanFonts();

    // Carrega fontes dinâmicas antes de instanciar os widgets
    JsonArrayConst fonts_arr = doc["fonts"].as<JsonArrayConst>();
    if (!fonts_arr.isNull() && !UIFont_LoadFonts(fonts_arr)) {
        return false;
    }

    const char* bg = doc["screen"]["bg_color"] | doc["bg_color"] | "#000000";
    lv_obj_set_style_bg_color(scr, UI_ParseHexColor(bg, lv_color_black()), 0);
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
        lv_align_t align = UI_ParseAlign(align_str);

        if (strcasecmp(type_str, "label") == 0) {
            lv_obj_t* lbl = lv_label_create(scr);
            lv_obj_set_style_pad_all(lbl, 0, 0);
            const char* font_name = w["font"] | "montserrat_14";
            lv_obj_set_style_text_font(lbl, UIFont_GetByName(font_name), 0);

            const char* color_str = w["color"] | "#FFFFFF";
            lv_obj_set_style_text_color(lbl, UI_ParseHexColor(color_str, lv_color_white()), 0);

            if (!w["bg_color"].isNull()) {
                lv_obj_set_style_bg_color(lbl, UI_ParseHexColor(w["bg_color"].as<const char*>(), lv_color_black()), 0);
                lv_obj_set_style_bg_opa(lbl, w["bg_opa"] | LV_OPA_COVER, 0);
            }
            if (!w["border_color"].isNull()) {
                lv_obj_set_style_border_color(lbl, UI_ParseHexColor(w["border_color"].as<const char*>(), lv_color_black()), 0);
                lv_obj_set_style_border_width(lbl, w["border_width"] | 1, 0);
            }
            if (!w["radius"].isNull()) {
                if (w["radius"].is<int>()) {
                    lv_obj_set_style_radius(lbl, w["radius"].as<int>(), 0);
                } else if (strcasecmp(w["radius"].as<const char*>(), "circle") == 0) {
                    lv_obj_set_style_radius(lbl, LV_RADIUS_CIRCLE, 0);
                }
            }
            if (!w["pad"].isNull()) {
                int p = w["pad"].as<int>();
                lv_obj_set_style_pad_all(lbl, p, 0);
            }
            if (!w["pad_x"].isNull()) {
                int px = w["pad_x"].as<int>();
                lv_obj_set_style_pad_left(lbl, px, 0);
                lv_obj_set_style_pad_right(lbl, px, 0);
            }
            if (!w["pad_y"].isNull()) {
                int py = w["pad_y"].as<int>();
                lv_obj_set_style_pad_top(lbl, py, 0);
                lv_obj_set_style_pad_bottom(lbl, py, 0);
            }

            const char* text_align_str = w["text_align"] | "left";
            lv_obj_set_style_text_align(lbl, UI_ParseTextAlign(text_align_str), 0);

            const char* initial_text = w["text"] | "";
            lv_label_set_text(lbl, initial_text);

            if (width != LV_SIZE_CONTENT) {
                lv_obj_set_width(lbl, width);
            }

            lv_obj_align(lbl, align, x, y);

            UIBinding_RegisterCondition(lbl, w);

            if (!w["value"].isNull()) {
                DynamicBinding bind;
                bind.expr = UI_ParseExpression(w["value"].as<const char*>(), false);
                bind.type = WIDGET_LABEL;
                bind.obj = lbl;
                bind.format = w["format"] | "";
                bind.series = nullptr;
                bind.chart_index = -1;
                UIBinding_RegisterWidget(bind);
            }
        }
        else if (strcasecmp(type_str, "image") == 0) {
            bool oom = false;
            const lv_img_dsc_t* icon_dsc = UIImage_CreateFromMsgPack(w, &oom);
            if (oom) {
                lv_obj_clean(scr);
                UIBinding_Clear();
                UIImage_CleanIcons();
                UIFont_CleanFonts();
                return false;
            }

            lv_obj_t* img = lv_img_create(scr);
            if (icon_dsc) {
                lv_img_set_src(img, icon_dsc);
            }

            if (!w["color"].isNull()) {
                lv_color_t c = UI_ParseHexColor(w["color"].as<const char*>());
                lv_obj_set_style_img_recolor(img, c, 0);
                lv_obj_set_style_img_recolor_opa(img, LV_OPA_COVER, 0);
            } else if (icon_dsc && (icon_dsc->header.cf == LV_IMG_CF_ALPHA_1BIT || icon_dsc->header.cf == LV_IMG_CF_ALPHA_8BIT)) {
                // Máscaras alfa sem cor definida: padrão branco para exibição
                lv_obj_set_style_img_recolor(img, lv_color_white(), 0);
                lv_obj_set_style_img_recolor_opa(img, LV_OPA_COVER, 0);
            }

            lv_obj_align(img, align, x, y);

            UIBinding_RegisterCondition(img, w);
        }
        else if (strcasecmp(type_str, "chart") == 0 || strcasecmp(type_str, "chart_multi") == 0) {
            bool is_multi = (strcasecmp(type_str, "chart_multi") == 0);
            lv_obj_t* chart = lv_chart_create(scr);
            int cw = (width == LV_SIZE_CONTENT) ? 212 : width;
            int ch = (height == LV_SIZE_CONTENT) ? 94 : height;
            lv_obj_set_size(chart, cw, ch);
            lv_obj_align(chart, align, x, y);

            lv_obj_set_style_bg_opa(chart, LV_OPA_TRANSP, 0);
            lv_obj_set_style_border_width(chart, 0, 0);
            lv_chart_set_div_line_count(chart, 0, 0);
            // LVGL lv_chart calcula ymin em (coords.y2 + 1 - pad_bottom) e xmax em (coords.x2 + 1 - pad_right);
            // com largura padrão de linha de 3 px, padding interno mínimo evita corte das linhas nos extremos.
            lv_obj_set_style_pad_left(chart, 1, LV_PART_MAIN);
            lv_obj_set_style_pad_right(chart, 2, LV_PART_MAIN);
            lv_obj_set_style_pad_top(chart, 1, LV_PART_MAIN);
            lv_obj_set_style_pad_bottom(chart, 2, LV_PART_MAIN);

            lv_chart_set_type(chart, LV_CHART_TYPE_LINE);
            lv_obj_set_style_bg_opa(chart, LV_OPA_50, LV_PART_ITEMS);
            lv_obj_set_style_size(chart, 0, LV_PART_INDICATOR);

            int pts = w["points"] | 30;
            lv_chart_set_point_count(chart, pts);
            lv_chart_set_range(chart, LV_CHART_AXIS_PRIMARY_Y, 0, 1000);

            int shared_tracker_idx = -1;
            if (!is_multi) {
                ChartScaleTracker ct;
                ct.chart_obj = chart;
                ct.points = pts;
                ct.has_y_min = !w["y_min"].isNull();
                ct.has_y_max = !w["y_max"].isNull();
                ct.cfg_y_min = ct.has_y_min ? w["y_min"].as<float>() : 0.0f;
                ct.cfg_y_max = ct.has_y_max ? w["y_max"].as<float>() : 100.0f;
                ct.auto_scale = w["auto_scale"].isNull() ? !ct.has_y_max : w["auto_scale"].as<bool>();
                shared_tracker_idx = UIBinding_RegisterChart(ct);
            }

            UIBinding_RegisterCondition(chart, w);

            if (!w["series"].isNull()) {
                JsonArrayConst series_arr = w["series"].as<JsonArrayConst>();
                for (JsonObjectConst s : series_arr) {
                    const char* s_color_str = s["color"] | "#00E676";
                    lv_color_t s_color = UI_ParseHexColor(s_color_str, lv_color_hex(0x00E676));
                    lv_chart_series_t* ser = lv_chart_add_series(chart, s_color, LV_CHART_AXIS_PRIMARY_Y);

                    int series_tracker_idx = shared_tracker_idx;
                    if (is_multi) {
                        ChartScaleTracker s_ct;
                        s_ct.chart_obj = chart;
                        s_ct.points = pts;
                        s_ct.has_y_min = !s["y_min"].isNull();
                        s_ct.has_y_max = !s["y_max"].isNull();
                        s_ct.cfg_y_min = s_ct.has_y_min ? s["y_min"].as<float>() : 0.0f;
                        s_ct.cfg_y_max = s_ct.has_y_max ? s["y_max"].as<float>() : 100.0f;
                        s_ct.auto_scale = s["auto_scale"].isNull() ? !s_ct.has_y_max : s["auto_scale"].as<bool>();
                        series_tracker_idx = UIBinding_RegisterChart(s_ct);
                    }

                    // condition da série
                    if (!s["condition"].isNull()) {
                        const char* s_cond_str = s["condition"].as<const char*>();
                        DynamicExpr s_cond = UI_ParseExpression(s_cond_str, true);
                        if (s_cond.key.length() > 0) {
                            VisibilityBinding vb;
                            vb.condition = s_cond;
                            vb.obj = nullptr;
                            vb.series = ser;
                            vb.chart_obj = chart;
                            vb.current_hidden = false;
                            UIBinding_RegisterVisibility(vb);
                        }
                    }

                    // value da série
                    if (!s["value"].isNull()) {
                        DynamicBinding bind;
                        bind.expr = UI_ParseExpression(s["value"].as<const char*>(), false);
                        bind.type = WIDGET_CHART_SERIES;
                        bind.obj = chart;
                        bind.format = "";
                        bind.series = ser;
                        bind.chart_index = series_tracker_idx;
                        UIBinding_RegisterWidget(bind);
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
            lv_obj_set_style_bg_color(box, UI_ParseHexColor(bg_color_str, lv_color_white()), 0);
            lv_obj_set_style_bg_opa(box, LV_OPA_COVER, 0);

            const char* radius_str = w["radius"] | "";
            if (strcasecmp(radius_str, "circle") == 0) {
                lv_obj_set_style_radius(box, LV_RADIUS_CIRCLE, 0);
            } else if (w["radius"].is<int>()) {
                lv_obj_set_style_radius(box, w["radius"].as<int>(), 0);
            }

            lv_obj_align(box, align, x, y);

            UIBinding_RegisterCondition(box, w);

            if (!w["value"].isNull()) {
                DynamicBinding bind;
                bind.expr = UI_ParseExpression(w["value"].as<const char*>(), false);
                bind.type = WIDGET_BOOLEAN_BOX;
                bind.obj = box;
                bind.format = "";
                bind.series = nullptr;
                bind.chart_index = -1;
                UIBinding_RegisterWidget(bind);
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
                lv_obj_set_style_bg_color(bar, UI_ParseHexColor(w["color"].as<const char*>()), LV_PART_INDICATOR);
            }
            if (!w["bg_color"].isNull()) {
                lv_obj_set_style_bg_color(bar, UI_ParseHexColor(w["bg_color"].as<const char*>()), LV_PART_MAIN);
            }

            lv_obj_align(bar, align, x, y);

            UIBinding_RegisterCondition(bar, w);

            if (!w["value"].isNull()) {
                DynamicBinding bind;
                bind.expr = UI_ParseExpression(w["value"].as<const char*>(), false);
                bind.type = WIDGET_BAR;
                bind.obj = bar;
                bind.format = "";
                bind.series = nullptr;
                bind.chart_index = -1;
                UIBinding_RegisterWidget(bind);
            }
        }
    }

    return true;
}
