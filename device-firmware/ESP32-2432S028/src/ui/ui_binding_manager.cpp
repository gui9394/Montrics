#include "ui/ui_binding_manager.h"
#include "ui/ui_format.h"
#include <math.h>

static std::vector<DynamicBinding> g_bindings;
static std::vector<VisibilityBinding> g_visibility_bindings;
static std::vector<ChartScaleTracker> g_charts;

static constexpr lv_coord_t CHART_NORM_MIN = 0;
static constexpr lv_coord_t CHART_NORM_MAX = 1000;

static lv_coord_t normalize_chart_value(float val, float min_v, float max_v) {
    float span = max_v - min_v;
    if (span <= 1e-6f) {
        return CHART_NORM_MIN;
    }
    float t = (val - min_v) / span;
    if (t < 0.0f) t = 0.0f;
    if (t > 1.0f) t = 1.0f;
    return (lv_coord_t)lroundf(t * (float)CHART_NORM_MAX);
}

// Copia o primeiro segmento de key (até o primeiro '.') sem alocar.
// Retorna false se a chave for vazia ou não couber no buffer.
static bool first_key_segment(const char* key, char* out, size_t cap) {
    size_t i = 0;
    while (key[i] != '\0' && key[i] != '.') {
        if (i + 1 >= cap) return false;
        out[i] = key[i];
        i++;
    }
    out[i] = '\0';
    return i > 0;
}

// true apenas quando o documento traz _status[<monitor>] booleano false.
// _status ausente (daemon antigo) ou não-booleano mantém o comportamento atual.
static bool telemetry_status_unavailable(const JsonDocument& doc, const DynamicBinding& bind) {
    JsonVariantConst status = doc["_status"];
    if (!status.is<JsonObjectConst>()) return false;

    char segment[64];
    if (!first_key_segment(bind.expr.key.c_str(), segment, sizeof(segment))) return false;

    JsonVariantConst flag = status[segment];
    return flag.is<bool>() && !flag.as<bool>();
}

static void compute_auto_scale(
    const ChartScaleTracker& ct,
    float obs_min,
    float obs_max,
    float& out_min,
    float& out_max
) {
    float target_min = ct.has_y_min ? ct.cfg_y_min : obs_min;
    float target_max = ct.has_y_max ? fmaxf(obs_max, ct.cfg_y_max) : obs_max;

    float raw_span = target_max - target_min;
    if (raw_span <= 1e-4f) {
        if (ct.has_y_min) {
            out_min = target_min;
            out_max = target_min + 1.0f;
        } else {
            out_min = target_min - 1.0f;
            out_max = target_max + 1.0f;
        }
        return;
    }

    float mag = powf(10.0f, floorf(log10f(raw_span)));
    float norm = raw_span / mag;
    float step = mag;
    if (norm <= 1.5f) step = 0.2f * mag;
    else if (norm <= 3.0f) step = 0.5f * mag;
    else if (norm <= 7.0f) step = 1.0f * mag;
    else step = 2.0f * mag;

    float pad = raw_span * 0.05f;
    out_min = ct.has_y_min ? ct.cfg_y_min : (floorf((target_min - pad) / step) * step);
    out_max = ceilf((target_max + pad) / step) * step;
    if (ct.has_y_max && out_max < ct.cfg_y_max) {
        out_max = ct.cfg_y_max;
    }
    if (out_max <= out_min) {
        out_max = out_min + step;
    }
}

static void renormalize_tracker_series(ChartScaleTracker& ct) {
    for (size_t b_idx : ct.binding_indices) {
        if (b_idx >= g_bindings.size()) continue;
        DynamicBinding& b = g_bindings[b_idx];
        if (!b.obj || !b.series) continue;

        lv_coord_t* y_arr = lv_chart_get_y_array(b.obj, b.series);
        if (!y_arr) continue;

        size_t len = b.raw_history.size();
        for (size_t k = 0; k < len; k++) {
            if (y_arr[k] != LV_CHART_POINT_NONE) {
                y_arr[k] = normalize_chart_value(b.raw_history[k], ct.eff_min, ct.eff_max);
            }
        }
    }
    if (ct.chart_obj) {
        lv_chart_refresh(ct.chart_obj);
    }
}

void UIBinding_Clear() {
    g_bindings.clear();
    g_visibility_bindings.clear();
    g_charts.clear();
}

void UIBinding_RegisterWidget(const DynamicBinding& binding) {
    size_t idx = g_bindings.size();
    g_bindings.push_back(binding);
    DynamicBinding& stored = g_bindings.back();

    if (stored.type == WIDGET_CHART_SERIES &&
        stored.chart_index >= 0 &&
        stored.chart_index < (int)g_charts.size()) {
        ChartScaleTracker& ct = g_charts[stored.chart_index];
        if (ct.points > 0) {
            stored.raw_history.assign((size_t)ct.points, 0.0f);
        }
        ct.binding_indices.push_back(idx);
    }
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
    if (!stored.auto_scale) {
        stored.eff_min = stored.cfg_y_min;
        stored.eff_max = (stored.cfg_y_max > stored.cfg_y_min) ? stored.cfg_y_max : (stored.cfg_y_min + 1.0f);
        stored.has_scale_initialized = true;
    } else {
        stored.eff_min = stored.has_y_min ? stored.cfg_y_min : 0.0f;
        stored.eff_max = stored.has_y_max ? stored.cfg_y_max : (stored.eff_min + 1.0f);
        stored.has_scale_initialized = false;
    }
    return idx;
}

void UIBinding_ApplyData(const JsonDocument& doc) {
    // 1. Atualiza visibilidade com base em condition
    for (auto& vb : g_visibility_bindings) {
        if (UI_ResolveKey(doc, vb.condition.key).isNull()) continue;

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
    for (auto& bind : g_bindings) {
        JsonVariantConst val = UI_ResolveKey(doc, bind.expr.key);
        if (val.isNull()) continue;
        if (bind.expr.has_second_key && UI_ResolveKey(doc, bind.expr.second_key).isNull()) continue;

        if (bind.type == WIDGET_LABEL) {
            char text_buffer[64];
            if (bind.expr.is_logical) {
                bool b = UI_EvaluateBool(bind.expr, doc);
                UI_FormatLabelBool(b, bind.format, text_buffer, sizeof(text_buffer));
            } else if (bind.expr.has_math) {
                float f = UI_EvaluateNumericDoc(bind.expr, doc);
                UI_FormatLabelFloat(f, bind.format, text_buffer, sizeof(text_buffer));
            } else {
                UI_FormatLabelValue(val, bind.format, text_buffer, sizeof(text_buffer));
            }
            lv_label_set_text(bind.obj, text_buffer);
        }
        else if (bind.type == WIDGET_CHART_SERIES && bind.series != nullptr) {
            if (telemetry_status_unavailable(doc, bind)) {
                lv_chart_set_next_value(bind.obj, bind.series, LV_CHART_POINT_NONE);
                continue;
            }

            float num_val = 0.0f;
            if (bind.expr.is_logical) {
                num_val = UI_EvaluateBool(bind.expr, doc) ? 1.0f : 0.0f;
            } else {
                num_val = UI_EvaluateNumericDoc(bind.expr, doc);
            }

            uint16_t slot = lv_chart_get_x_start_point(bind.obj, bind.series);
            if (slot < bind.raw_history.size()) {
                bind.raw_history[slot] = num_val;
            }

            if (bind.chart_index < 0 || bind.chart_index >= (int)g_charts.size()) {
                lv_chart_set_next_value(bind.obj, bind.series, normalize_chart_value(num_val, 0.0f, 100.0f));
                continue;
            }

            ChartScaleTracker& ct = g_charts[bind.chart_index];
            lv_coord_t norm_val = normalize_chart_value(num_val, ct.eff_min, ct.eff_max);
            lv_chart_set_next_value(bind.obj, bind.series, norm_val);

            bool series_hidden = (bind.series->hidden != 0);
            if (ct.auto_scale && !series_hidden) {
                float obs_min = 0.0f;
                float obs_max = 0.0f;
                bool has_obs = false;

                for (size_t b_idx : ct.binding_indices) {
                    if (b_idx >= g_bindings.size()) continue;
                    const DynamicBinding& b = g_bindings[b_idx];
                    if (!b.obj || !b.series || b.series->hidden != 0) continue;

                    const lv_coord_t* y_arr = lv_chart_get_y_array(b.obj, b.series);
                    if (!y_arr) continue;

                    size_t len = b.raw_history.size();
                    for (size_t k = 0; k < len; k++) {
                        if (y_arr[k] != LV_CHART_POINT_NONE) {
                            float v = b.raw_history[k];
                            if (!has_obs) {
                                obs_min = v;
                                obs_max = v;
                                has_obs = true;
                            } else {
                                if (v < obs_min) obs_min = v;
                                if (v > obs_max) obs_max = v;
                            }
                        }
                    }
                }

                if (has_obs) {
                    float new_min = ct.eff_min;
                    float new_max = ct.eff_max;
                    compute_auto_scale(ct, obs_min, obs_max, new_min, new_max);

                    if (!ct.has_scale_initialized ||
                        fabsf(new_min - ct.eff_min) > 1e-4f ||
                        fabsf(new_max - ct.eff_max) > 1e-4f) {
                        ct.eff_min = new_min;
                        ct.eff_max = new_max;
                        ct.has_scale_initialized = true;
                        renormalize_tracker_series(ct);
                    }
                }
            }
        }
        else if (bind.type == WIDGET_BAR) {
            int num_val = 0;
            if (bind.expr.is_logical) {
                num_val = UI_EvaluateBool(bind.expr, doc) ? 100 : 0;
            } else {
                num_val = (int)lroundf(UI_EvaluateNumericDoc(bind.expr, doc));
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
