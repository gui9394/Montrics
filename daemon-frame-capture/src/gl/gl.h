/*
 * Copied and reduced from MangoHud stable v0.8.4 (commit
 * 992103e4fb744897826de04ea00a2f71e7018214), src/gl/gl.h.
 * MangoHud is distributed under the MIT License:
 * Copyright (c) 2020 flightlessmango. See daemon-frame-capture/THIRD_PARTY_LICENSES.md.
 *
 * Montrics alterations: this header carries the declarations of all the
 * GLX/EGL entry points hooked by the frame-capture layer (including the
 * loader-resolved GLX entry points used by the reduced hooks), without any
 * HUD/renderer declarations and without any glad declarations. The include
 * guard was renamed and <stdint.h> is included so the header is
 * self-contained; no glad copy is needed by the reduced code. The EGL
 * damage-swap entry points (KHR and EXT variants) were added alongside the
 * existing EGL swap declaration.
 */
#pragma once
#ifndef MONTRICS_CAPTURE_GL_GL_H
#define MONTRICS_CAPTURE_GL_GL_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif //__cplusplus

void *glXCreateContext(void *, void *, void *, int);
void glXDestroyContext(void *, void *);
void glXSwapBuffers(void *, void *);
void glXSwapIntervalEXT(void *, void *, int);
int glXSwapIntervalSGI(int);
int glXSwapIntervalMESA(unsigned int);
int glXGetSwapIntervalMESA(void);
int glXMakeContextCurrent(void *, void *, void *, void *);
int glXMakeCurrent(void *, void *, void *);
void *glXGetCurrentContext(void);
void *glXGetCurrentDrawable(void);
void *glXGetCurrentReadDrawable(void);
void *glXCreateContextAttribsARB(void *dpy, void *config, void *share_context, int direct, const int *attrib_list);

void *glXGetProcAddress(const unsigned char *);
void *glXGetProcAddressARB(const unsigned char *);
int glXQueryDrawable(void *dpy, void *glxdraw, int attr, unsigned int *value);

int64_t glXSwapBuffersMscOML(void *dpy, void *drawable, int64_t target_msc, int64_t divisor, int64_t remainder);

unsigned int eglSwapBuffers(void *, void *);
unsigned int eglSwapBuffersWithDamageKHR(void *dpy, void *surf, int *rects, int n_rects);
unsigned int eglSwapBuffersWithDamageEXT(void *dpy, void *surf, const int *rects, int n_rects);
void *eglGetPlatformDisplay(unsigned int, void *, const intptr_t *);
void *eglGetDisplay(void *);
unsigned int eglDestroyContext(void *, void *);
void *eglGetProcAddress(const char *);
int eglTerminate(void *);

void *eglGetPlatformDisplayEXT(unsigned int platform, void *native_display, const intptr_t *attrib_list);

#ifdef __cplusplus
}
#endif //__cplusplus

#endif //MONTRICS_CAPTURE_GL_GL_H
