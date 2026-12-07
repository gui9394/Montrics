#include "hal/display_driver.h"
#include "hal/backlight.h"
#include "hal/config_storage.h"
#include <TFT_eSPI.h>
#include <lvgl.h>
#include <string.h>

static TFT_eSPI tft = TFT_eSPI();
static lv_disp_drv_t disp_drv;
static lv_disp_t* disp_handle = nullptr;
static char current_rotation[24] = "landscape";

static int parse_rotation_str(const char* name) {
    if (!name) return -1;
    if (strcasecmp(name, "portrait") == 0) return 0;
    if (strcasecmp(name, "landscape") == 0) return 1;
    if (strcasecmp(name, "portrait_inverted") == 0) return 2;
    if (strcasecmp(name, "landscape_inverted") == 0) return 3;
    return -1;
}

static const char* rotation_id_to_name(int rot) {
    switch (rot) {
        case 0: return "portrait";
        case 1: return "landscape";
        case 2: return "portrait_inverted";
        case 3: return "landscape_inverted";
        default: return "landscape";
    }
}

static void my_disp_flush(lv_disp_drv_t *drv, const lv_area_t *area, lv_color_t *color_p) {
    uint32_t w = (area->x2 - area->x1 + 1);
    uint32_t h = (area->y2 - area->y1 + 1);

    tft.startWrite();
    tft.setAddrWindow(area->x1, area->y1, w, h);
    tft.pushColors((uint16_t *)&color_p->full, w * h, true);
    tft.endWrite();

    lv_disp_flush_ready(drv);
}

void DisplayDriver_DMAWait() {
    // Reservado para sincronização DMA se necessário
}

void DisplayDriver_ClearScreen() {
    tft.fillScreen(TFT_BLACK);
}

void DisplayDriver_Init() {
    tft.begin();

    // Lê rotação persistida no NVS Flash
    String saved_rot = ConfigStorage_GetRotation("landscape");
    int rot_id = 1; // Padrão "landscape"
    int parsed = parse_rotation_str(saved_rot.c_str());
    if (parsed >= 0) {
        rot_id = parsed;
    }

    const char* rot_name = rotation_id_to_name(rot_id);
    strncpy(current_rotation, rot_name, sizeof(current_rotation) - 1);
    current_rotation[sizeof(current_rotation) - 1] = '\0';

    tft.setRotation(rot_id);
    tft.fillScreen(TFT_BLACK);

    // Inicializa backlight desligado
    Backlight_Init();

    lv_init();

    // Buffer para o LVGL (20 linhas: 320 * 20 pixels = 12.8 KB)
    static const uint32_t maxDimension = 320;
    static const uint32_t bufLines = 20;
    static const uint32_t bufSize = maxDimension * bufLines;
    static lv_color_t buf[bufSize];
    static lv_disp_draw_buf_t draw_buf;
    lv_disp_draw_buf_init(&draw_buf, buf, NULL, bufSize);

    // Inicializa o driver de display do LVGL
    lv_disp_drv_init(&disp_drv);
    disp_drv.hor_res = tft.width();
    disp_drv.ver_res = tft.height();
    disp_drv.flush_cb = my_disp_flush;
    disp_drv.draw_buf = &draw_buf;
    disp_handle = lv_disp_drv_register(&disp_drv);
}

bool DisplayDriver_SetRotation(const char* rotation_name, bool saveToNVS) {
    int rot_id = parse_rotation_str(rotation_name);
    if (rot_id < 0) {
        return false;
    }

    const char* normalized_name = rotation_id_to_name(rot_id);
    strncpy(current_rotation, normalized_name, sizeof(current_rotation) - 1);
    current_rotation[sizeof(current_rotation) - 1] = '\0';

    tft.setRotation(rot_id);
    tft.fillScreen(TFT_BLACK);

    if (disp_handle) {
        disp_drv.hor_res = tft.width();
        disp_drv.ver_res = tft.height();
        lv_disp_drv_update(disp_handle, &disp_drv);
    }

    if (saveToNVS) {
        ConfigStorage_SetRotation(current_rotation);
    }

    return true;
}

const char* DisplayDriver_GetRotation() {
    return current_rotation;
}

uint16_t DisplayDriver_GetWidth() {
    return (uint16_t)tft.width();
}

uint16_t DisplayDriver_GetHeight() {
    return (uint16_t)tft.height();
}
