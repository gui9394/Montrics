#include "ui/ui_image_manager.h"
#include "ui/ui_style.h"
#include <vector>
#include <stdlib.h>
#include <string.h>

static std::vector<DynamicIcon> g_dynamic_icons;

void UIImage_CleanIcons() {
    for (auto& item : g_dynamic_icons) {
        if (item.data) {
            free(item.data);
            item.data = nullptr;
        }
        if (item.dsc) {
            free(item.dsc);
            item.dsc = nullptr;
        }
    }
    g_dynamic_icons.clear();
}

const lv_img_dsc_t* UIImage_CreateFromMsgPack(const JsonObjectConst& w, bool* out_oom) {
    if (out_oom) *out_oom = false;

    if (!w["data"].is<ArduinoJson::MsgPackBinary>()) {
        return nullptr;
    }

    ArduinoJson::MsgPackBinary bin = w["data"].as<ArduinoJson::MsgPackBinary>();
    if (!bin.data() || bin.size() == 0) {
        return nullptr;
    }

    int w_px = w["w"] | w["width"] | 0;
    int h_px = w["h"] | w["height"] | 0;

    uint8_t cf = LV_IMG_CF_ALPHA_8BIT;
    if (w["cf"].is<int>()) {
        cf = (uint8_t)w["cf"].as<int>();
    } else if (w["cf"].is<const char*>()) {
        cf = UI_ParseColorFormat(w["cf"].as<const char*>());
    }

    if (w_px <= 0 || h_px <= 0) {
        return nullptr;
    }

    uint8_t* pixel_buf = (uint8_t*)malloc(bin.size());
    if (!pixel_buf) {
        if (out_oom) *out_oom = true;
        return nullptr;
    }

    memcpy(pixel_buf, bin.data(), bin.size());
    lv_img_dsc_t* dsc = (lv_img_dsc_t*)malloc(sizeof(lv_img_dsc_t));
    if (!dsc) {
        free(pixel_buf);
        if (out_oom) *out_oom = true;
        return nullptr;
    }

    memset(dsc, 0, sizeof(lv_img_dsc_t));
    dsc->header.cf = cf;
    dsc->header.always_zero = 0;
    dsc->header.reserved = 0;
    dsc->header.w = (uint32_t)w_px;
    dsc->header.h = (uint32_t)h_px;
    dsc->data_size = (uint32_t)bin.size();
    dsc->data = pixel_buf;

    g_dynamic_icons.push_back({dsc, pixel_buf});
    return dsc;
}
