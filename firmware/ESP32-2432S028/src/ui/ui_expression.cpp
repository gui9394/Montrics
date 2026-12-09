#include "ui/ui_expression.h"
#include <ctype.h>
#include <stdlib.h>
#include <string.h>

static bool is_ident_start(char c) {
    return isalpha((unsigned char)c) || c == '_';
}

static bool is_ident_char(char c) {
    return isalnum((unsigned char)c) || c == '_' || c == '.';
}

static bool parse_linear_ops(const String& rest, float& scale, float& offset, bool require_op) {
    const char* p = rest.c_str();
    bool parsed_any = false;

    while (*p != '\0') {
        while (*p != '\0' && isspace((unsigned char)*p)) p++;
        if (*p == '\0') break;

        char op = *p++;
        if (op != '*' && op != '/' && op != '+' && op != '-') {
            return false;
        }

        while (*p != '\0' && isspace((unsigned char)*p)) p++;
        if (*p == '\0') return false;

        char* endptr = nullptr;
        float operand = strtof(p, &endptr);
        if (endptr == p) {
            return false;
        }

        if (op == '*') {
            scale *= operand;
            offset *= operand;
        } else if (op == '/') {
            if (operand == 0.0f) return false;
            scale /= operand;
            offset /= operand;
        } else if (op == '+') {
            offset += operand;
        } else {
            offset -= operand;
        }

        parsed_any = true;
        p = endptr;
    }

    return !require_op || parsed_any;
}

static bool parse_two_key_sum(const String& inner, String& key1, String& key2, int8_t& second_sign) {
    String trimmed = inner;
    trimmed.trim();
    int len = (int)trimmed.length();
    if (len == 0 || !is_ident_start(trimmed[0])) return false;

    int k1_end = 1;
    while (k1_end < len && is_ident_char(trimmed[k1_end])) k1_end++;

    int pos = k1_end;
    while (pos < len && isspace((unsigned char)trimmed[pos])) pos++;
    if (pos >= len) return false;

    char op = trimmed[pos];
    if (op != '+' && op != '-') return false;
    pos++;

    while (pos < len && isspace((unsigned char)trimmed[pos])) pos++;
    if (pos >= len || !is_ident_start(trimmed[pos])) return false;

    int k2_start = pos;
    int k2_end = k2_start + 1;
    while (k2_end < len && is_ident_char(trimmed[k2_end])) k2_end++;

    for (int i = k2_end; i < len; i++) {
        if (!isspace((unsigned char)trimmed[i])) return false;
    }

    key1 = trimmed.substring(0, k1_end);
    key2 = trimmed.substring(k2_start, k2_end);
    second_sign = (op == '+') ? 1 : -1;
    return true;
}

static bool parse_linear_math(const String& s, DynamicExpr& expr) {
    String trimmed = s;
    trimmed.trim();
    int len = (int)trimmed.length();
    if (len == 0) return false;

    String key1;
    String key2;
    bool has_second = false;
    int8_t second_sign = 1;
    String rest;

    if (trimmed[0] == '(') {
        int close_idx = trimmed.indexOf(')');
        if (close_idx <= 1) return false;
        String inner = trimmed.substring(1, close_idx);
        if (!parse_two_key_sum(inner, key1, key2, second_sign)) {
            return false;
        }
        has_second = true;
        rest = trimmed.substring(close_idx + 1);
        rest.trim();
    } else {
        if (!is_ident_start(trimmed[0])) return false;
        int key_end = 1;
        while (key_end < len && is_ident_char(trimmed[key_end])) key_end++;
        if (key_end >= len) return false;

        key1 = trimmed.substring(0, key_end);
        String after_k1 = trimmed.substring(key_end);
        after_k1.trim();
        if (after_k1.length() == 0) return false;

        if ((after_k1[0] == '+' || after_k1[0] == '-')) {
            int p = 1;
            while (p < (int)after_k1.length() && isspace((unsigned char)after_k1[p])) p++;
            if (p < (int)after_k1.length() && is_ident_start(after_k1[p])) {
                int k2_end = p + 1;
                while (k2_end < (int)after_k1.length() && is_ident_char(after_k1[k2_end])) k2_end++;
                key2 = after_k1.substring(p, k2_end);
                second_sign = (after_k1[0] == '+') ? 1 : -1;
                has_second = true;
                rest = after_k1.substring(k2_end);
                rest.trim();
            } else {
                rest = after_k1;
            }
        } else {
            rest = after_k1;
        }
    }

    float scale = 1.0f;
    float offset = 0.0f;
    if (!parse_linear_ops(rest, scale, offset, !has_second)) {
        return false;
    }

    expr.key = key1;
    expr.second_key = key2;
    expr.has_second_key = has_second;
    expr.second_sign = second_sign;
    expr.op = OP_DIRECT_VALUE;
    expr.is_logical = false;
    expr.has_math = true;
    expr.scale = scale;
    expr.offset = offset;
    return true;
}

DynamicExpr UI_ParseExpression(const char* expr_str, bool default_is_condition) {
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

    // 4. Expressão aritmética linear simples em value: chave [*|/ fator] [+|- offset]
    if (!default_is_condition && parse_linear_math(s, expr)) {
        return expr;
    }

    // 5. Sem operadores lógicos ou aritméticos explícitos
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

JsonVariantConst UI_ResolveKey(const JsonDocument& doc, const String& key_path) {
    const char* p = key_path.c_str();
    if (!p || *p == '\0') {
        return JsonVariantConst();
    }

    const char* dot = strchr(p, '.');
    if (!dot) {
        return doc[p];
    }

    JsonVariantConst current = doc.as<JsonVariantConst>();
    char segment[64];
    while (*p != '\0') {
        dot = strchr(p, '.');
        size_t seg_len = dot ? (size_t)(dot - p) : strlen(p);
        if (seg_len == 0 || seg_len >= sizeof(segment)) {
            return JsonVariantConst();
        }
        memcpy(segment, p, seg_len);
        segment[seg_len] = '\0';

        current = current[segment];
        if (current.isNull()) {
            return current;
        }

        if (!dot) {
            break;
        }
        p = dot + 1;
        if (*p == '\0') {
            return JsonVariantConst();
        }
    }
    return current;
}

bool UI_EvaluateBool(const DynamicExpr& expr, const JsonDocument& doc) {
    JsonVariantConst val = UI_ResolveKey(doc, expr.key);
    if (val.isNull()) return true;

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

    float num_val = UI_EvaluateNumeric(expr, val);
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

float UI_EvaluateNumeric(const DynamicExpr& expr, const JsonVariantConst& val) {
    float num = val.as<float>();
    return expr.has_math ? (num * expr.scale + expr.offset) : num;
}

float UI_EvaluateNumericDoc(const DynamicExpr& expr, const JsonDocument& doc) {
    float num = UI_ResolveKey(doc, expr.key).as<float>();
    if (expr.has_second_key) {
        num += (float)expr.second_sign * UI_ResolveKey(doc, expr.second_key).as<float>();
    }
    return expr.has_math ? (num * expr.scale + expr.offset) : num;
}
