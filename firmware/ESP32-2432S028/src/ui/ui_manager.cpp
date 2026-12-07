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
static JsonDocument g_cached_layout;
static bool g_has_cached_layout = false;
static JsonDocument g_latest_data;
static bool g_has_latest_data = false;

static bool g_is_sleeping = false;
static bool g_splash_active = false;
static unsigned long g_splash_end_millis = 0;
static bool g_layout_pending = false;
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
    UIImage_CleanIcons();
    UIFont_CleanFonts();
    UISplash_Draw(g_baud_rate);
    UIBinding_Clear();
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

    g_layout_pending = false;
    g_has_layout = false;
}

void UI_Sleep() {
    if (g_is_sleeping) return;

    g_is_sleeping = true;
    Backlight_Set(false);

    // Limpa a GRAM do hardware no escuro para apagar completamente o layout antigo
    DisplayDriver_ClearScreen();

    // Reseta estado para evitar persistência de dados antigos
    g_has_latest_data = false;
    g_has_layout = false;
}

void UI_WakeUp() {
    if (!g_is_sleeping) return;

    g_is_sleeping = false;
    g_splash_active = false;

    if (!g_has_layout) {
        UI_DrawSplashScreen();
        Backlight_Set(true);
    }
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

bool UI_RestoreLayout() {
    if (g_has_cached_layout) {
        return UI_LoadLayout(g_cached_layout);
    }
    return false;
}

void UI_OnRotationChanged() {
    lv_obj_t* scr = lv_scr_act();
    lv_obj_clean(scr);
    lv_obj_clear_flag(scr, LV_OBJ_FLAG_SCROLLABLE);

    if (g_splash_active) {
        UI_DrawSplashScreen();
    } else if (g_has_cached_layout) {
        UI_RestoreLayout();
        if (g_has_latest_data) {
            UI_ApplyData(g_latest_data);
        }
    }
}

bool UI_LoadLayout(const JsonDocument& doc) {
    if (&doc != &g_cached_layout) {
        g_cached_layout = doc;
        g_has_cached_layout = true;
    }

    // Inicia a exibição dos dados diretamente sem reter a tela na splash
    g_is_sleeping = false;
    g_splash_active = false;
    g_layout_pending = false;
    g_has_latest_data = false; // Garante que nenhum dado da sessão anterior seja reaproveitado!

    bool ok = UIWidget_BuildLayout(g_cached_layout);
    if (ok) {
        g_has_layout = true;
        // Força a renderização imediata do novo layout antes de ligar a luz de fundo
        lv_refr_now(NULL);
        Backlight_Set(true);
    }
    return ok;
}

void UI_UpdateData(const JsonDocument& doc) {
    if (&doc != &g_latest_data) {
        g_latest_data = doc;
        g_has_latest_data = true;
    }

    if (!g_has_layout) {
        return;
    }

    g_is_sleeping = false;
    g_splash_active = false;
    UI_ApplyData(doc);
    Backlight_Set(true);
}

void UI_Update() {
    if (g_splash_active) {
        if (millis() >= g_splash_end_millis) {
            g_splash_active = false;
            // Ao plugar na energia: a splash apareceu por 2s e agora APAGA!
            if (!g_has_layout) {
                UI_Sleep();
            } else if (g_has_latest_data) {
                UI_ApplyData(g_latest_data);
                Backlight_Set(true);
            }
        }
    }
}

const lv_font_t* UI_GetFontByName(const char* font_name) {
    return UIFont_GetByName(font_name);
}
