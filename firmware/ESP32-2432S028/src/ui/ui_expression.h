#ifndef UI_EXPRESSION_H
#define UI_EXPRESSION_H

#include <Arduino.h>
#include <ArduinoJson.h>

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
    String second_key;
    ExprOp op = OP_DIRECT_VALUE;
    float threshold = 0.0f;
    bool is_logical = false;
    bool has_math = false;
    bool has_second_key = false;
    int8_t second_sign = 1;
    float scale = 1.0f;
    float offset = 0.0f;
};

DynamicExpr UI_ParseExpression(const char* expr_str, bool default_is_condition);
JsonVariantConst UI_ResolveKey(const JsonDocument& doc, const String& key_path);
bool UI_EvaluateBool(const DynamicExpr& expr, const JsonDocument& doc);
float UI_EvaluateNumeric(const DynamicExpr& expr, const JsonVariantConst& val);
float UI_EvaluateNumericDoc(const DynamicExpr& expr, const JsonDocument& doc);

#endif // UI_EXPRESSION_H
