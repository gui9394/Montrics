#include "ui/ui_format.h"
#include <stdio.h>

void UI_FormatLabelBool(bool b, const String& format, char* out, size_t max_len) {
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

void UI_FormatLabelValue(const JsonVariantConst& v, const String& format, char* out, size_t max_len) {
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
