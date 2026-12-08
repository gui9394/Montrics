#include "ui/ui_format.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

static bool format_replace_val(const char* fmt, const char* val_str, char* out, size_t max_len) {
    if (!fmt || max_len == 0) return false;
    const char* match = strstr(fmt, "{val}");
    if (!match) return false;

    size_t out_pos = 0;
    const char* cursor = fmt;
    size_t val_len = strlen(val_str);

    while (match && out_pos + 1 < max_len) {
        size_t chunk_len = (size_t)(match - cursor);
        size_t copy_chunk = (chunk_len < max_len - 1 - out_pos) ? chunk_len : (max_len - 1 - out_pos);
        if (copy_chunk > 0) {
            memcpy(out + out_pos, cursor, copy_chunk);
            out_pos += copy_chunk;
        }

        size_t copy_val = (val_len < max_len - 1 - out_pos) ? val_len : (max_len - 1 - out_pos);
        if (copy_val > 0) {
            memcpy(out + out_pos, val_str, copy_val);
            out_pos += copy_val;
        }

        cursor = match + 5; // strlen("{val}")
        match = strstr(cursor, "{val}");
    }

    if (out_pos + 1 < max_len) {
        size_t tail_len = strlen(cursor);
        size_t copy_tail = (tail_len < max_len - 1 - out_pos) ? tail_len : (max_len - 1 - out_pos);
        if (copy_tail > 0) {
            memcpy(out + out_pos, cursor, copy_tail);
            out_pos += copy_tail;
        }
    }

    out[out_pos] = '\0';
    return true;
}

static void format_float_str(float f, char* val_str, size_t val_max) {
    if (f == (int)f) {
        snprintf(val_str, val_max, "%d", (int)f);
    } else {
        snprintf(val_str, val_max, "%.1f", f);
    }
}

static void apply_numeric_format(const char* val_str, int int_val, float float_val, const String& format, char* out, size_t max_len) {
    const char* fmt = format.c_str();
    if (!fmt || fmt[0] == '\0') {
        snprintf(out, max_len, "%s", val_str);
        return;
    }

    // Suporte a substituição de macro "{val}" sem alocações em heap
    if (format_replace_val(fmt, val_str, out, max_len)) {
        return;
    }

    // Suporte a especificação no estilo printf: %d, %.1f, %s
    if (strchr(fmt, '%') != nullptr) {
        if (strstr(fmt, "%d") != nullptr || strstr(fmt, "%i") != nullptr) {
            snprintf(out, max_len, fmt, int_val);
            return;
        } else if (strstr(fmt, "%f") != nullptr || strstr(fmt, "%.") != nullptr) {
            snprintf(out, max_len, fmt, float_val);
            return;
        } else if (strstr(fmt, "%s") != nullptr) {
            snprintf(out, max_len, fmt, val_str);
            return;
        }
    }

    // Fallback: valor formatado simples
    snprintf(out, max_len, "%s", val_str);
}

void UI_FormatLabelBool(bool b, const String& format, char* out, size_t max_len) {
    const char* val_str = b ? "ON" : "OFF";
    const char* fmt = format.c_str();

    if (!fmt || fmt[0] == '\0') {
        snprintf(out, max_len, "%s", val_str);
        return;
    }

    if (format_replace_val(fmt, val_str, out, max_len)) {
        return;
    }

    if (strstr(fmt, "%d") != nullptr || strstr(fmt, "%i") != nullptr) {
        snprintf(out, max_len, fmt, b ? 1 : 0);
        return;
    }

    if (strstr(fmt, "%s") != nullptr) {
        snprintf(out, max_len, fmt, val_str);
        return;
    }

    snprintf(out, max_len, "%s", val_str);
}

void UI_FormatLabelFloat(float f, const String& format, char* out, size_t max_len) {
    char val_str[32];
    format_float_str(f, val_str, sizeof(val_str));
    apply_numeric_format(val_str, (int)roundf(f), f, format, out, max_len);
}

void UI_FormatLabelValue(const JsonVariantConst& v, const String& format, char* out, size_t max_len) {
    char val_str[32];

    if (v.is<int>()) {
        snprintf(val_str, sizeof(val_str), "%d", v.as<int>());
    } else if (v.is<float>()) {
        format_float_str(v.as<float>(), val_str, sizeof(val_str));
    } else if (v.is<const char*>()) {
        snprintf(val_str, sizeof(val_str), "%s", v.as<const char*>());
    } else if (v.is<bool>()) {
        snprintf(val_str, sizeof(val_str), "%s", v.as<bool>() ? "ON" : "OFF");
    } else {
        snprintf(val_str, sizeof(val_str), "%s", v.as<String>().c_str());
    }

    apply_numeric_format(val_str, v.as<int>(), v.as<float>(), format, out, max_len);
}
