#include "ui/ui_splash.h"
#include <lvgl.h>
#include <stdio.h>

LV_IMG_DECLARE(montrics_large);

void UISplash_Draw(unsigned long baud_rate) {
    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);
    lv_obj_clear_flag(scr, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_set_style_bg_color(scr, lv_color_black(), 0);
    lv_obj_set_style_bg_opa(scr, LV_OPA_COVER, 0);

    // Ícone oficial Montrics Telemetry Wave (84x84) Suave em Branco
    lv_obj_t* icon = lv_img_create(scr);
    lv_img_set_src(icon, &montrics_large);
    lv_obj_set_style_img_recolor(icon, lv_color_white(), 0); // Branco
    lv_obj_set_style_img_recolor_opa(icon, LV_OPA_COVER, 0);
    lv_obj_align(icon, LV_ALIGN_CENTER, 0, -24);

    // Título Principal "Montrics"
    lv_obj_t* title = lv_label_create(scr);
    lv_label_set_text(title, "Montrics");
    lv_obj_set_style_text_font(title, &lv_font_montserrat_20, 0);
    lv_obj_set_style_text_color(title, lv_color_white(), 0);
    lv_obj_align(title, LV_ALIGN_CENTER, 0, 30);

    // Rodapé Esquerdo: "ESP32-2432S028"
    lv_obj_t* foot_left = lv_label_create(scr);
    lv_label_set_text(foot_left, "ESP32-2432S028");
    lv_obj_set_style_text_font(foot_left, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(foot_left, lv_color_hex(0x555C68), 0);
    lv_obj_align(foot_left, LV_ALIGN_BOTTOM_LEFT, 16, -10);

    // Rodapé Direito: Baud Rate dinâmico
    char baud_str[24];
    snprintf(baud_str, sizeof(baud_str), "%lu bps", baud_rate);
    lv_obj_t* foot_right = lv_label_create(scr);
    lv_label_set_text(foot_right, baud_str);
    lv_obj_set_style_text_font(foot_right, &lv_font_montserrat_10, 0);
    lv_obj_set_style_text_color(foot_right, lv_color_hex(0x555C68), 0);
    lv_obj_align(foot_right, LV_ALIGN_BOTTOM_RIGHT, -16, -10);
}
