/*
 * Copied from MangoHud stable v0.8.4 (commit
 * 992103e4fb744897826de04ea00a2f71e7018214), src/loaders/loader_glx.h.
 * MangoHud is distributed under the MIT License:
 * Copyright (c) 2020 flightlessmango. See daemon-frame-capture/THIRD_PARTY_LICENSES.md.
 *
 * Montrics alterations: none to the declarations; this notice was added to
 * mark the provenance.
 */
#pragma once
#include "gl/gl.h"
#include <dlfcn.h>

class glx_loader {
 public:
  glx_loader();
  ~glx_loader();

  bool Load();
  bool IsLoaded() { return loaded_; }

  decltype(&::glXGetProcAddress) GetProcAddress;
  decltype(&::glXGetProcAddressARB) GetProcAddressARB;
  decltype(&::glXCreateContext) CreateContext;
  decltype(&::glXCreateContextAttribsARB) CreateContextAttribs;
  decltype(&::glXCreateContextAttribsARB) CreateContextAttribsARB;
  decltype(&::glXDestroyContext) DestroyContext;
  decltype(&::glXGetCurrentDrawable) GetCurrentDrawable;
  decltype(&::glXGetCurrentReadDrawable) GetCurrentReadDrawable;
  decltype(&::glXSwapBuffers) SwapBuffers;
  decltype(&::glXSwapIntervalEXT) SwapIntervalEXT;
  decltype(&::glXSwapIntervalSGI) SwapIntervalSGI;
  decltype(&::glXSwapIntervalMESA) SwapIntervalMESA;
  decltype(&::glXGetSwapIntervalMESA) GetSwapIntervalMESA;
  decltype(&::glXMakeContextCurrent) MakeContextCurrent;
  decltype(&::glXMakeCurrent) MakeCurrent;
  decltype(&::glXGetCurrentContext) GetCurrentContext;
  decltype(&::glXQueryDrawable) QueryDrawable;
  decltype(&::glXSwapBuffersMscOML) SwapBuffersMscOML;

 private:
  void CleanUp(bool unload);

  bool loaded_;

  // Disallow copy constructor and assignment operator.
  glx_loader(const glx_loader&);
  void operator=(const glx_loader&);
};
