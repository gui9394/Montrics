#include "ui/ui_style.h"
#include <stdlib.h>
#include <string.h>

lv_color_t UI_ParseHexColor(const char* hex_str, lv_color_t default_color) {
    if (!hex_str || strlen(hex_str) == 0) return default_color;
    const char* ptr = hex_str;
    if (ptr[0] == '#') ptr++;
    else if (ptr[0] == '0' && (ptr[1] == 'x' || ptr[1] == 'X')) ptr += 2;
    uint32_t val = strtoul(ptr, NULL, 16);
    return lv_color_hex(val);
}

lv_align_t UI_ParseAlign(const char* align_str, lv_align_t default_align) {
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

lv_text_align_t UI_ParseTextAlign(const char* align_str, lv_text_align_t default_align) {
    if (!align_str) return default_align;
    if (strcasecmp(align_str, "center") == 0) return LV_TEXT_ALIGN_CENTER;
    if (strcasecmp(align_str, "right") == 0) return LV_TEXT_ALIGN_RIGHT;
    if (strcasecmp(align_str, "left") == 0) return LV_TEXT_ALIGN_LEFT;
    return default_align;
}

uint8_t UI_ParseColorFormat(const char* cf_str) {
    if (!cf_str) return LV_IMG_CF_ALPHA_8BIT;
    if (strcasecmp(cf_str, "alpha_1bit") == 0 || strcasecmp(cf_str, "1bit") == 0 || strcasecmp(cf_str, "alpha1") == 0) {
        return LV_IMG_CF_ALPHA_1BIT;
    }
    if (strcasecmp(cf_str, "alpha_8bit") == 0 || strcasecmp(cf_str, "8bit") == 0 || strcasecmp(cf_str, "alpha8") == 0 || strcasecmp(cf_str, "alpha") == 0) {
        return LV_IMG_CF_ALPHA_8BIT;
    }
    if (strcasecmp(cf_str, "true_color_alpha") == 0 || strcasecmp(cf_str, "rgba") == 0 || strcasecmp(cf_str, "rgb565a8") == 0 || strcasecmp(cf_str, "rgba5658") == 0) {
        return LV_IMG_CF_TRUE_COLOR_ALPHA;
    }
    if (strcasecmp(cf_str, "true_color") == 0 || strcasecmp(cf_str, "rgb565") == 0 || strcasecmp(cf_str, "rgb") == 0) {
        return LV_IMG_CF_TRUE_COLOR;
    }
    return LV_IMG_CF_ALPHA_8BIT;
}
