#include "ui/ui_expression.h"
#include <ctype.h>
#include <stdlib.h>

static bool parse_linear_math(const String& s, DynamicExpr& expr) {
    int len = (int)s.length();
    int key_end = 0;
    while (key_end < len) {
        char c = s[key_end];
        if (isspace((unsigned char)c) || c == '*' || c == '/' || c == '+' || c == '-') {
            break;
        }
        key_end++;
    }

    if (key_end == 0 || key_end >= len) {
        return false;
    }

    String rest = s.substring(key_end);
    rest.trim();
    if (rest.length() == 0) {
        return false;
    }

    float scale = 1.0f;
    float offset = 0.0f;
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

    if (!parsed_any) return false;

    expr.key = s.substring(0, key_end);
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

bool UI_EvaluateBool(const DynamicExpr& expr, const JsonDocument& doc) {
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
