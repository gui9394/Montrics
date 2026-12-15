/*
 * Copied from MangoHud stable v0.8.4 (commit
 * 992103e4fb744897826de04ea00a2f71e7018214), src/loaders/loader_x11.h.
 * MangoHud is distributed under the MIT License:
 * Copyright (c) 2020 flightlessmango. See daemon-frame-capture/THIRD_PARTY_LICENSES.md.
 *
 * Montrics alterations: none to the declarations when <X11/Xlib.h> is
 * available; when it is not (the declared syntax check has no extra
 * include path and the host may lack libX11-devel), minimal declarations
 * of the resolved entry points are provided instead of including the
 * header, so this loader stays self-contained. This notice was added to
 * mark the provenance.
 */
#pragma once
#if defined(__has_include) && __has_include(<X11/Xlib.h>)
#include <X11/Xlib.h>
#else
/* Minimal declarations used only when <X11/Xlib.h> is unavailable. */
typedef struct _XDisplay Display;
typedef unsigned long KeySym;
typedef unsigned char KeyCode;
#ifdef __cplusplus
extern "C" {
#endif
Display *XOpenDisplay(const char *);
int XCloseDisplay(Display *);
int XDefaultScreen(Display *);
int XQueryKeymap(Display *, void *);
KeyCode XKeysymToKeycode(Display *, KeySym);
KeySym XStringToKeysym(const char *);
int XGetGeometry(Display *, void *, void *, int *, int *, unsigned int *, unsigned int *, unsigned int *);
int XQueryExtension(Display *, const char *, int *, int *, int *);
#ifdef __cplusplus
}
#endif
#endif
#include <memory>

#include <string>
#include <dlfcn.h>

class libx11_loader {
 public:
  libx11_loader();
  libx11_loader(const std::string& library_name) { Load(library_name); }
  ~libx11_loader();

  bool Load(const std::string& library_name);
  bool IsLoaded() { return loaded_; }

  decltype(&::XOpenDisplay) XOpenDisplay;
  decltype(&::XCloseDisplay) XCloseDisplay;
  decltype(&::XDefaultScreen) XDefaultScreen;
  decltype(&::XQueryKeymap) XQueryKeymap;
  decltype(&::XKeysymToKeycode) XKeysymToKeycode;
  decltype(&::XStringToKeysym) XStringToKeysym;
  decltype(&::XGetGeometry) XGetGeometry;
  decltype(&::XQueryExtension) XQueryExtension;


 private:
  void CleanUp(bool unload);

  void* library_ = nullptr;
  bool loaded_ = false;

  // Disallow copy constructor and assignment operator.
  libx11_loader(const libx11_loader&);
  void operator=(const libx11_loader&);
};

std::shared_ptr<libx11_loader> get_libx11();
