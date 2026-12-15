/*
 * Copied from MangoHud stable v0.8.4 (commit
 * 992103e4fb744897826de04ea00a2f71e7018214), src/real_dlsym.h.
 * MangoHud is distributed under the MIT License:
 * Copyright (c) 2020 flightlessmango. See daemon-frame-capture/THIRD_PARTY_LICENSES.md.
 * Montrics alterations: none to the declarations in task 2.1; this notice
 * was added to mark the provenance.
 */
#pragma once
#ifndef MANGOHUD_REAL_DLSYM_H
#define MANGOHUD_REAL_DLSYM_H

#define EXPORT_C_(type) extern "C" __attribute__((__visibility__("default"))) type

#ifdef __cplusplus
extern "C" {
#endif
void *real_dlopen(const char *filename, int flag);
void* real_dlsym( void*, const char* );
void* get_proc_address(const char* name);
char* real_dlerror(void);
#ifdef __cplusplus
}
#endif

#endif //MANGOHUD_REAL_DLSYM_H
