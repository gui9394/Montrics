#include "ui/ui_manager.h"
#include "ui/ui_splash.h"
#include "ui/ui_widget_factory.h"
#include "ui/ui_binding_manager.h"
#include "ui/ui_font_manager.h"
#include "ui/ui_image_manager.h"
#include "hal/display_driver.h"
#include "hal/backlight.h"
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

static SemaphoreHandle_t g_ui_mutex = nullptr;
static unsigned long g_baud_rate = SERIAL_BAUD_RATE;

static bool g_has_layout = false;

static bool g_is_sleeping = false;
static bool g_splash_active = false;
static unsigned long g_splash_end_millis = 0;
static const unsigned long SPLASH_DURATION_MILLIS = 2000;

void UI_Lock() {
    if (g_ui_mutex) {
        xSemaphoreTakeRecursive(g_ui_mutex, portMAX_DELAY);
    }
}

bool UI_TryLock(uint32_t timeout_ms) {
    if (g_ui_mutex) {
        return xSemaphoreTakeRecursive(g_ui_mutex, pdMS_TO_TICKS(timeout_ms)) == pdTRUE;
    }
    return true;
}

void UI_Unlock() {
    if (g_ui_mutex) {
        xSemaphoreGiveRecursive(g_ui_mutex);
    }
}

static void UI_DrawSplashScreen() {
    lv_obj_clean(lv_scr_act());
    UIBinding_Clear();
    UIImage_CleanIcons();
    UIFont_CleanFonts();
    UISplash_Draw(g_baud_rate);
    g_has_layout = false;
}

void UI_SetBaudRate(unsigned long baud_rate) {
    g_baud_rate = baud_rate;
}

void UI_Init(unsigned long baud_rate) {
    if (!g_ui_mutex) {
        g_ui_mutex = xSemaphoreCreateRecursiveMutex();
    }

    g_baud_rate = baud_rate;

    // Exibe a tela de splash inicial do Montrics por 2 segundos ao inicializar
    UI_DrawSplashScreen();
    Backlight_Set(true);

    g_is_sleeping = false;
    g_splash_active = true;
    g_splash_end_millis = millis() + SPLASH_DURATION_MILLIS;

    g_has_layout = false;
}

void UI_Sleep() {
    if (g_is_sleeping) return;

    g_is_sleeping = true;
    Backlight_Set(false);

    // Limpa a GRAM do hardware no escuro mantendo a árvore LVGL em RAM para retomada rápida
    DisplayDriver_ClearScreen();
}

void UI_WakeUp() {
    if (!g_is_sleeping) return;

    g_is_sleeping = false;
    g_splash_active = false;

    if (!g_has_layout) {
        UI_DrawSplashScreen();
    } else {
        lv_obj_invalidate(lv_scr_act());
    }
    lv_refr_now(NULL);
    Backlight_Set(true);
}

bool UI_IsSleeping() {
    return g_is_sleeping;
}

bool UI_IsSplashActive() {
    return g_splash_active;
}

bool UI_HasLayout() {
    return g_has_layout;
}

void UI_SetConnected(bool connected) {
    if (!connected) {
        UI_Sleep();
    } else {
        UI_WakeUp();
    }
}

static void UI_ApplyData(const JsonDocument& doc) {
    if (!g_has_layout) return;

    Backlight_Set(true);
    UIBinding_ApplyData(doc);
}

void UI_OnRotationChanged() {
    lv_obj_t* scr = lv_scr_act();
    lv_obj_clear_flag(scr, LV_OBJ_FLAG_SCROLLABLE);

    if (g_splash_active) {
        UI_DrawSplashScreen();
        lv_refr_now(NULL);
    } else if (g_has_layout) {
        lv_obj_update_layout(scr);
        lv_obj_invalidate(scr);
        lv_refr_now(NULL);
    } else {
        lv_obj_clean(scr);
    }
}

bool UI_LoadLayout(const JsonDocument& doc) {
    // Inicia a exibição dos dados diretamente sem reter a tela na splash
    g_is_sleeping = false;
    g_splash_active = false;

    bool ok = UIWidget_BuildLayout(doc);
    g_has_layout = ok;
    if (ok) {
        // Força a renderização imediata do novo layout antes de ligar a luz de fundo
        lv_refr_now(NULL);
        Backlight_Set(true);
    }
    return ok;
}

void UI_UpdateData(const JsonDocument& doc) {
    if (!g_has_layout) {
        return;
    }

    bool was_sleeping = g_is_sleeping;
    g_is_sleeping = false;
    g_splash_active = false;
    UI_ApplyData(doc);
    if (was_sleeping) {
        // Repinta toda a tela caso a GRAM tenha sido apagada durante UI_Sleep()
        lv_obj_invalidate(lv_scr_act());
        lv_refr_now(NULL);
    }
    Backlight_Set(true);
}

void UI_Update() {
    if (g_splash_active) {
        if (millis() >= g_splash_end_millis) {
            g_splash_active = false;
            // Ao plugar na energia: a splash apareceu por 2s e agora APAGA!
            if (!g_has_layout) {
                UI_Sleep();
            }
        }
    }
}

const lv_font_t* UI_GetFontByName(const char* font_name) {
    return UIFont_GetByName(font_name);
}
