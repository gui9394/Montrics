#include "hal/config_storage.h"
#include <Preferences.h>

static const char* NVS_NAMESPACE = "montrics";
static const char* KEY_ROTATION = "rot";

void ConfigStorage_Init() {
    // Inicialização se necessária no futuro
}

String ConfigStorage_GetRotation(const char* default_rot) {
    Preferences prefs;
    String rot = default_rot;
    if (prefs.begin(NVS_NAMESPACE, true)) {
        rot = prefs.getString(KEY_ROTATION, default_rot);
        prefs.end();
    }
    return rot;
}

bool ConfigStorage_SetRotation(const char* rotation) {
    if (!rotation) return false;
    Preferences prefs;
    if (prefs.begin(NVS_NAMESPACE, false)) {
        size_t written = prefs.putString(KEY_ROTATION, rotation);
        prefs.end();
        return written > 0;
    }
    return false;
}
