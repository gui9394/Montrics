/*
 * Copied and reduced from MangoHud stable v0.8.4 (commit
 * 992103e4fb744897826de04ea00a2f71e7018214), src/gl/inject_glx.cpp.
 * MangoHud is distributed under the MIT License:
 * Copyright (c) 2020 flightlessmango. See daemon-frame-capture/THIRD_PARTY_LICENSES.md.
 *
 * Montrics alterations: ImGui/overlay rendering (do_imgui_swap,
 * imgui_create, gl_hud, gl_renderer), spdlog, config, blacklist,
 * fps_limiter and glad were removed; the swap-interval and context
 * bookkeeping that only served the overlay was dropped and those hooks
 * now forward directly to the real functions. Each intercepted swap
 * (glXSwapBuffers, glXSwapBuffersMscOML) calls montrics_capture_emit()
 * at most once (only when the GL opt-in below is enabled) and then the
 * real function obtained from the loader, which is always called.
 */
#include <array>
#include <cstdint>
#include <cstdlib>
#include <cstring>

#include "real_dlsym.h"
#include "loaders/loader_glx.h"
#include "../capture_emit.h"

static glx_loader glx;

/// Opt-in lives here (not in the shim): emit only when
/// MONTRICS_CAPTURE_GL_ENABLE is exactly "1" and the escape hatch
/// MONTRICS_CAPTURE_GL_DISABLE is unset (the latter always wins).
static bool montrics_capture_gl_enabled()
{
    const char *enable = std::getenv("MONTRICS_CAPTURE_GL_ENABLE");
    if (!enable || std::strcmp(enable, "1") != 0)
        return false;
    return std::getenv("MONTRICS_CAPTURE_GL_DISABLE") == nullptr;
}

static void* get_glx_proc_address(const char* name) {
    glx.Load();

    void *func = nullptr;
    if (glx.GetProcAddress)
        func = glx.GetProcAddress( (const unsigned char*) name );

    if (!func && glx.GetProcAddressARB)
        func = glx.GetProcAddressARB( (const unsigned char*) name );

    if (!func)
        func = get_proc_address( name );

    return func;
}

EXPORT_C_(void) glXDestroyContext(void *dpy, void *ctx)
{
    glx.Load();

    if (glx.DestroyContext)
        glx.DestroyContext(dpy, ctx);
}

EXPORT_C_(void) glXSwapBuffers(void* dpy, void* drawable) {
    glx.Load();

    if (montrics_capture_gl_enabled())
        montrics_capture_emit();
    if (glx.SwapBuffers)
        glx.SwapBuffers(dpy, drawable);
}

EXPORT_C_(int64_t) glXSwapBuffersMscOML(void* dpy, void* drawable, int64_t target_msc, int64_t divisor, int64_t remainder)
{
    glx.Load();
    if (!glx.SwapBuffersMscOML)
        return -1;

    if (montrics_capture_gl_enabled())
        montrics_capture_emit();
    return glx.SwapBuffersMscOML(dpy, drawable, target_msc, divisor, remainder);
}

EXPORT_C_(void) glXSwapIntervalEXT(void *dpy, void *draw, int interval) {
    glx.Load();
    if (!glx.SwapIntervalEXT)
        return;

    glx.SwapIntervalEXT(dpy, draw, interval);
}

EXPORT_C_(int) glXSwapIntervalSGI(int interval) {
    glx.Load();
    if (!glx.SwapIntervalSGI)
        return -1;

    glx.SwapIntervalSGI(interval);
    return 0;
}

EXPORT_C_(int) glXSwapIntervalMESA(unsigned int interval) {
    glx.Load();
    if (!glx.SwapIntervalMESA)
        return -1;

    glx.SwapIntervalMESA(interval);
    return 0;
}

EXPORT_C_(int) glXGetSwapIntervalMESA() {
    glx.Load();
    if (!glx.GetSwapIntervalMESA)
        return 0;

    return glx.GetSwapIntervalMESA();
}

struct func_ptr {
   const char *name;
   void *ptr;
};

static std::array<const func_ptr, 9> name_to_funcptr_map = {{
#define ADD_HOOK(fn) { #fn, (void *) fn }
   ADD_HOOK(glXGetProcAddress),
   ADD_HOOK(glXGetProcAddressARB),
   ADD_HOOK(glXDestroyContext),
   ADD_HOOK(glXSwapBuffers),
   ADD_HOOK(glXSwapBuffersMscOML),

   ADD_HOOK(glXSwapIntervalEXT),
   ADD_HOOK(glXSwapIntervalSGI),
   ADD_HOOK(glXSwapIntervalMESA),
   ADD_HOOK(glXGetSwapIntervalMESA),
#undef ADD_HOOK
}};

EXPORT_C_(void *) mangohud_find_glx_ptr(const char *name);
EXPORT_C_(void *) mangohud_find_glx_ptr(const char *name)
{
   for (auto& func : name_to_funcptr_map) {
      if (strcmp(name, func.name) == 0)
         return func.ptr;
   }

   return nullptr;
}

EXPORT_C_(void *) glXGetProcAddress(const unsigned char* procName) {
    void *real_func = get_glx_proc_address((const char*)procName);
    void *func = mangohud_find_glx_ptr( (const char*)procName );

    if (func && real_func)
        return func;

    return real_func;
}

EXPORT_C_(void *) glXGetProcAddressARB(const unsigned char* procName) {
    void *real_func = get_glx_proc_address((const char*)procName);
    void *func = mangohud_find_glx_ptr( (const char*)procName );
    if (func && real_func)
        return func;

    return real_func;
}
