#include "display_hal.h"
#include <TFT_eSPI.h>
#include <lvgl.h>

static TFT_eSPI tft = TFT_eSPI();

/* LVGL display flush callback */
void my_disp_flush(lv_disp_drv_t *disp_drv, const lv_area_t *area, lv_color_t *color_p)
{
    uint32_t w = (area->x2 - area->x1 + 1);
    uint32_t h = (area->y2 - area->y1 + 1);

    tft.startWrite();
    tft.setAddrWindow(area->x1, area->y1, w, h);
    tft.pushColors((uint16_t *)&color_p->full, w * h, true);
    tft.endWrite();

    lv_disp_flush_ready(disp_drv);
}

#define CYD_BL_PIN 21

void DisplayHAL_Init()
{
    tft.begin();
    tft.setRotation(1); // Paisagem (Landscape 320x240)
    tft.fillScreen(TFT_BLACK);

    // O tft.begin() liga o backlight por padrão. Forçamos para ficar DESLIGADO no boot.
    pinMode(CYD_BL_PIN, OUTPUT);
    digitalWrite(CYD_BL_PIN, LOW);

    lv_init();

    // Buffer para o LVGL (1/10 da tela)
    static const uint32_t screenWidth  = 320;
    static const uint32_t screenHeight = 240;
    static const uint32_t bufSize = screenWidth * 10; 
    
    static lv_color_t buf[bufSize];
    static lv_disp_draw_buf_t draw_buf;
    lv_disp_draw_buf_init(&draw_buf, buf, NULL, bufSize);

    // Inicializa o driver de display do LVGL
    static lv_disp_drv_t disp_drv;
    lv_disp_drv_init(&disp_drv);
    disp_drv.hor_res = screenWidth;
    disp_drv.ver_res = screenHeight;
    disp_drv.flush_cb = my_disp_flush;
    disp_drv.draw_buf = &draw_buf;
    lv_disp_drv_register(&disp_drv);
}

void DisplayHAL_SetBacklight(bool enable) {
    digitalWrite(CYD_BL_PIN, enable ? HIGH : LOW);
}
