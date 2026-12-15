/*
 * Copied and reduced from MangoHud stable v0.8.4 (commit
 * 992103e4fb744897826de04ea00a2f71e7018214), src/gl/inject_egl.cpp.
 * MangoHud is distributed under the MIT License:
 * Copyright (c) 2020 flightlessmango. See daemon-frame-capture/THIRD_PARTY_LICENSES.md.
 *
 * Montrics alterations: all HUD/overlay rendering, logging, per-context
 * state, display-server integration and frame limiting were removed.
 * eglSwapBuffers now calls montrics_capture_emit exactly once before
 * forwarding to the real function. The remaining hooks forward to the
 * real EGL functions resolved through get_egl_proc_address().
 * eglSwapBuffersWithDamageKHR and eglSwapBuffersWithDamageEXT were
 * added in the same style: each emits exactly once (when capture is
 * enabled) before forwarding its arguments unchanged to the real
 * function. All EGL hooks return their failure value without emitting
 * when the real function does not resolve (null pfn guard).
 */
#include <array>
#include <cstdlib>
#include <cstring>
#include <stdlib.h>
#include <string.h>
#include <dlfcn.h>
#include "capture_emit.h"
#include "elfhacks.h"
#include "gl/gl.h"
#include "real_dlsym.h"

EXPORT_C_(void *) eglGetProcAddress(const char *procName);

static bool montrics_capture_gl_enabled(void)
{
    const char *enable = getenv("MONTRICS_CAPTURE_GL_ENABLE");
    const char *disable = getenv("MONTRICS_CAPTURE_GL_DISABLE");
    if (disable != NULL)
        return false;
    return enable != NULL && strcmp(enable, "1") == 0;
}

static void *get_egl_proc_address(const char *name)
{
    void *func = nullptr;
    static void *(*pfn_eglGetProcAddress)(const char *) = nullptr;

    const char *egl_simple_load_env = getenv("MANGOHUD_EGL_SIMPLE_LOAD");
    const bool enable_egl_simple_load = egl_simple_load_env ? egl_simple_load_env[0] == '1' : false;

    if (!pfn_eglGetProcAddress && enable_egl_simple_load)
    {
        static void *handle = real_dlopen("libEGL.so.1", RTLD_LAZY);

        if (handle)
            pfn_eglGetProcAddress = reinterpret_cast<decltype(pfn_eglGetProcAddress)>(real_dlsym(handle, "eglGetProcAddress"));
    }

    const char *libs[] = {
        "*libEGL.so.*",
        "*libEGL_mesa.so.*",
        "*libEGL_nvidia.so.*"
    };

    if (!pfn_eglGetProcAddress) {
        eh_obj_t lib_egl;
        int ret;

        for (unsigned int i = 0; i < sizeof(libs) / sizeof(*libs); i++)
        {
            ret = eh_find_obj(&lib_egl, libs[i]);

            if (ret) continue;

            eh_find_sym(&lib_egl, "eglGetProcAddress", (void **)&pfn_eglGetProcAddress);
            eh_destroy_obj(&lib_egl);

            if (pfn_eglGetProcAddress) break;
        }
    }

    if (pfn_eglGetProcAddress)
        func = pfn_eglGetProcAddress(name);

    if (!func)
        func = get_proc_address(name);

    return func;
}

EXPORT_C_(unsigned int) eglDestroyContext(void *dpy, void *ctx);
EXPORT_C_(unsigned int) eglDestroyContext(void *dpy, void *ctx)
{
    static unsigned int (*pfn_eglDestroyContext)(void *dpy, void *ctx) = nullptr;

    if (!pfn_eglDestroyContext)
        pfn_eglDestroyContext = reinterpret_cast<decltype(pfn_eglDestroyContext)>(get_egl_proc_address("eglDestroyContext"));

    if (!pfn_eglDestroyContext)
        return 0;

    return pfn_eglDestroyContext(dpy, ctx);
}

EXPORT_C_(unsigned int) eglSwapBuffers(void *dpy, void *surf);
EXPORT_C_(unsigned int) eglSwapBuffers(void *dpy, void *surf)
{
    static unsigned int (*pfn_eglSwapBuffers)(void *, void *) = nullptr;
    if (!pfn_eglSwapBuffers)
        pfn_eglSwapBuffers = reinterpret_cast<decltype(pfn_eglSwapBuffers)>(get_egl_proc_address("eglSwapBuffers"));

    if (!pfn_eglSwapBuffers)
        return 0;

    if (montrics_capture_gl_enabled())
        montrics_capture_emit();

    return pfn_eglSwapBuffers(dpy, surf);
}

EXPORT_C_(unsigned int) eglSwapBuffersWithDamageKHR(void *dpy, void *surf, int *rects, int n_rects);
EXPORT_C_(unsigned int) eglSwapBuffersWithDamageKHR(void *dpy, void *surf, int *rects, int n_rects)
{
    static unsigned int (*pfn_eglSwapBuffersWithDamageKHR)(void *, void *, int *, int) = nullptr;
    if (!pfn_eglSwapBuffersWithDamageKHR)
        pfn_eglSwapBuffersWithDamageKHR = reinterpret_cast<decltype(pfn_eglSwapBuffersWithDamageKHR)>(get_egl_proc_address("eglSwapBuffersWithDamageKHR"));

    if (!pfn_eglSwapBuffersWithDamageKHR)
        return 0;

    if (montrics_capture_gl_enabled())
        montrics_capture_emit();

    return pfn_eglSwapBuffersWithDamageKHR(dpy, surf, rects, n_rects);
}

EXPORT_C_(unsigned int) eglSwapBuffersWithDamageEXT(void *dpy, void *surf, const int *rects, int n_rects);
EXPORT_C_(unsigned int) eglSwapBuffersWithDamageEXT(void *dpy, void *surf, const int *rects, int n_rects)
{
    static unsigned int (*pfn_eglSwapBuffersWithDamageEXT)(void *, void *, const int *, int) = nullptr;
    if (!pfn_eglSwapBuffersWithDamageEXT)
        pfn_eglSwapBuffersWithDamageEXT = reinterpret_cast<decltype(pfn_eglSwapBuffersWithDamageEXT)>(get_egl_proc_address("eglSwapBuffersWithDamageEXT"));

    if (!pfn_eglSwapBuffersWithDamageEXT)
        return 0;

    if (montrics_capture_gl_enabled())
        montrics_capture_emit();

    return pfn_eglSwapBuffersWithDamageEXT(dpy, surf, rects, n_rects);
}

EXPORT_C_(void *) eglGetPlatformDisplay(unsigned int platform, void *native_display, const intptr_t *attrib_list);
EXPORT_C_(void *) eglGetPlatformDisplay(unsigned int platform, void *native_display, const intptr_t *attrib_list)
{
    static void *(*pfn_eglGetPlatformDisplay)(unsigned int, void *, const intptr_t *) = nullptr;

    if (!pfn_eglGetPlatformDisplay)
        pfn_eglGetPlatformDisplay = reinterpret_cast<decltype(pfn_eglGetPlatformDisplay)>(get_egl_proc_address("eglGetPlatformDisplay"));

    if (!pfn_eglGetPlatformDisplay)
        return NULL;

    return pfn_eglGetPlatformDisplay(platform, native_display, attrib_list);
}

EXPORT_C_(void *) eglGetPlatformDisplayEXT(unsigned int platform, void *native_display, const intptr_t *attrib_list);
EXPORT_C_(void *) eglGetPlatformDisplayEXT(unsigned int platform, void *native_display, const intptr_t *attrib_list)
{
    static void *(*pfn_eglGetPlatformDisplayEXT)(unsigned int, void *, const intptr_t *) = nullptr;

    if (!pfn_eglGetPlatformDisplayEXT)
        pfn_eglGetPlatformDisplayEXT = reinterpret_cast<decltype(pfn_eglGetPlatformDisplayEXT)>(get_egl_proc_address("eglGetPlatformDisplayEXT"));

    if (!pfn_eglGetPlatformDisplayEXT)
        return NULL;

    return pfn_eglGetPlatformDisplayEXT(platform, native_display, attrib_list);
}

EXPORT_C_(void *) eglGetDisplay(void *native_display);
EXPORT_C_(void *) eglGetDisplay(void *native_display)
{
    static void *(*pfn_eglGetDisplay)(void *) = nullptr;

    if (!pfn_eglGetDisplay)
        pfn_eglGetDisplay = reinterpret_cast<decltype(pfn_eglGetDisplay)>(get_egl_proc_address("eglGetDisplay"));

    if (!pfn_eglGetDisplay)
        return NULL;

    return pfn_eglGetDisplay(native_display);
}

EXPORT_C_(int) eglTerminate(void *display);
EXPORT_C_(int) eglTerminate(void *display)
{
    static int (*pfn_eglTerminate)(void *) = nullptr;

    if (!pfn_eglTerminate)
        pfn_eglTerminate = reinterpret_cast<decltype(pfn_eglTerminate)>(get_egl_proc_address("eglTerminate"));

    if (!pfn_eglTerminate)
        return 0;

    return pfn_eglTerminate(display);
}

struct func_ptr {
    const char *name;
    void *ptr;
};

static std::array<const func_ptr, 9> name_to_funcptr_map = {{
#define ADD_HOOK(fn) { #fn, (void *) fn }
    ADD_HOOK(eglDestroyContext),
    ADD_HOOK(eglGetDisplay),
    ADD_HOOK(eglGetPlatformDisplay),
    ADD_HOOK(eglGetPlatformDisplayEXT),
    ADD_HOOK(eglGetProcAddress),
    ADD_HOOK(eglSwapBuffers),
    ADD_HOOK(eglSwapBuffersWithDamageEXT),
    ADD_HOOK(eglSwapBuffersWithDamageKHR),
    ADD_HOOK(eglTerminate)
#undef ADD_HOOK
}};

EXPORT_C_(void *) mangohud_find_egl_ptr(const char *name);
EXPORT_C_(void *) mangohud_find_egl_ptr(const char *name)
{
    for (auto &func : name_to_funcptr_map) {
        if (strcmp(name, func.name) == 0)
            return func.ptr;
    }

    return nullptr;
}

EXPORT_C_(void *) eglGetProcAddress(const char *procName)
{
    void *real_func = get_egl_proc_address(procName);
    void *func = mangohud_find_egl_ptr(procName);
    if (func && real_func)
        return func;

    return real_func;
}
