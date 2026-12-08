#ifndef UI_BINDING_MANAGER_H
#define UI_BINDING_MANAGER_H

#include "ui/ui_expression.h"
#include <ArduinoJson.h>
#include <lvgl.h>
#include <vector>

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
    std::vector<float> raw_history;
};

struct VisibilityBinding {
    DynamicExpr condition;
    lv_obj_t* obj;             // Widget lv_obj_t* (ou nullptr se for série)
    lv_chart_series_t* series; // Série (ou nullptr se for widget)
    lv_obj_t* chart_obj;       // Chart dono da série
    bool current_hidden;       // Estado atual de ocultação no LVGL
};

struct ChartScaleTracker {
    lv_obj_t* chart_obj = nullptr;
    int points = 30;
    bool auto_scale = true;
    bool has_y_min = false;
    bool has_y_max = false;
    float cfg_y_min = 0.0f;
    float cfg_y_max = 100.0f;
    float eff_min = 0.0f;
    float eff_max = 100.0f;
    bool has_scale_initialized = false;
    std::vector<size_t> binding_indices;
};

void UIBinding_Clear();
void UIBinding_RegisterWidget(const DynamicBinding& binding);
void UIBinding_RegisterVisibility(const VisibilityBinding& vb);
void UIBinding_RegisterCondition(lv_obj_t* obj, const JsonObjectConst& w);
int UIBinding_RegisterChart(const ChartScaleTracker& tracker);
void UIBinding_ApplyData(const JsonDocument& doc);

#endif // UI_BINDING_MANAGER_H
