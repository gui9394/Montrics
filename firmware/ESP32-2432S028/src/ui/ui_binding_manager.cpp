#include "ui/ui_binding_manager.h"
#include "ui/ui_format.h"

static std::vector<DynamicBinding> g_bindings;
static std::vector<VisibilityBinding> g_visibility_bindings;
static std::vector<ChartScaleTracker> g_charts;

void UIBinding_Clear() {
    g_bindings.clear();
    g_visibility_bindings.clear();
    g_charts.clear();
}

void UIBinding_RegisterWidget(const DynamicBinding& binding) {
    g_bindings.push_back(binding);
}

void UIBinding_RegisterVisibility(const VisibilityBinding& vb) {
    g_visibility_bindings.push_back(vb);
}

void UIBinding_RegisterCondition(lv_obj_t* obj, const JsonObjectConst& w) {
    if (!w["condition"].isNull()) {
        const char* cond_str = w["condition"].as<const char*>();
        DynamicExpr cond = UI_ParseExpression(cond_str, true);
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

int UIBinding_RegisterChart(const ChartScaleTracker& tracker) {
    int idx = (int)g_charts.size();
    g_charts.push_back(tracker);
    ChartScaleTracker& stored = g_charts.back();
    stored.head = 0;
    stored.count = 0;
    if (stored.auto_scale && stored.points > 0) {
        stored.history.assign((size_t)(stored.points * 2), 0);
    } else {
        stored.history.clear();
    }
    return idx;
}

void UIBinding_ApplyData(const JsonDocument& doc) {
    // 1. Atualiza visibilidade com base em condition
    for (auto& vb : g_visibility_bindings) {
        if (doc[vb.condition.key].isNull()) continue;

        bool is_visible = UI_EvaluateBool(vb.condition, doc);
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
                bool b = UI_EvaluateBool(bind.expr, doc);
                UI_FormatLabelBool(b, bind.format, text_buffer, sizeof(text_buffer));
            } else {
                UI_FormatLabelValue(val, bind.format, text_buffer, sizeof(text_buffer));
            }
            lv_label_set_text(bind.obj, text_buffer);
        }
        else if (bind.type == WIDGET_CHART_SERIES && bind.series != nullptr) {
            int num_val = 0;
            if (bind.expr.is_logical) {
                num_val = UI_EvaluateBool(bind.expr, doc) ? 1 : 0;
            } else {
                num_val = val.as<int>();
            }
            lv_chart_set_next_value(bind.obj, bind.series, num_val);

            bool series_hidden = (bind.series->hidden != 0);

            if (!series_hidden && bind.chart_index >= 0 && bind.chart_index < (int)g_charts.size()) {
                ChartScaleTracker& ct = g_charts[bind.chart_index];
                if (ct.auto_scale && !ct.history.empty()) {
                    if (num_val > 0) {
                        ct.history[ct.head] = num_val;
                        ct.head = (ct.head + 1) % ct.history.size();
                        if (ct.count < ct.history.size()) {
                            ct.count++;
                        }

                        int current_max = ct.y_max;
                        for (size_t i = 0; i < ct.count; i++) {
                            if (ct.history[i] > current_max) current_max = ct.history[i];
                        }
                        int step = 20;
                        if (current_max <= 20) step = 4;
                        else if (current_max <= 40) step = 10;
                        int scaled_max = ((current_max + step - 1) / step) * step;
                        if (ct.y_max >= 60 && scaled_max < 60) scaled_max = 60;
                        lv_chart_set_range(ct.chart_obj, LV_CHART_AXIS_PRIMARY_Y, ct.y_min, scaled_max);
                    }
                }
            }
        }
        else if (bind.type == WIDGET_BAR) {
            int num_val = 0;
            if (bind.expr.is_logical) {
                num_val = UI_EvaluateBool(bind.expr, doc) ? 100 : 0;
            } else {
                num_val = val.as<int>();
            }
            lv_bar_set_value(bind.obj, num_val, LV_ANIM_OFF);
        }
        else if (bind.type == WIDGET_BOOLEAN_BOX) {
            bool is_active = false;
            if (bind.expr.is_logical) {
                is_active = UI_EvaluateBool(bind.expr, doc);
            } else {
                is_active = val.as<bool>();
            }
            lv_obj_set_style_bg_opa(bind.obj, is_active ? LV_OPA_COVER : LV_OPA_20, 0);
        }
    }
}
