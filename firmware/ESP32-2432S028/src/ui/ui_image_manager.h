#ifndef UI_IMAGE_MANAGER_H
#define UI_IMAGE_MANAGER_H

#include <ArduinoJson.h>
#include <lvgl.h>

struct DynamicIcon {
    lv_img_dsc_t* dsc;
    uint8_t* data;
};

void UIImage_CleanIcons();
const lv_img_dsc_t* UIImage_CreateFromMsgPack(const JsonObjectConst& w, bool* out_oom = nullptr);

#endif // UI_IMAGE_MANAGER_H
