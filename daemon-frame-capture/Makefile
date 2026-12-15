CC = gcc
CXX = g++

CFLAGS = -O2 -Wall -DHAVE_X11
CXXFLAGS = -O2 -Wall -std=c++17 -DHAVE_X11
SHARED_FLAGS = -fPIC -shared
INCLUDES = -Isrc -Iinclude
VK_INCLUDES = -I/usr/local/include
LDLIBS = -ldl -lpthread

SHIM = libmontrics_capture_shim.so
GL = libmontrics_capture_gl.so
VK = libmontrics_capture_vk.so

SHIM_32 = libmontrics_capture_shim_32.so
GL_32 = libmontrics_capture_gl_32.so
VK_32 = libmontrics_capture_vk_32.so
ARCH32_FLAGS = -m32 -nostartfiles -L/usr/lib/i386-linux-gnu
# -nostartfiles omits crtbeginS.o/crtendS.o, which define __dso_handle
# (needed by C++ static initializers); link them explicitly instead.
CRTBEGIN_S_32 = $(shell $(CC) -m32 -print-file-name=crtbeginS.o)
CRTEND_S_32 = $(shell $(CC) -m32 -print-file-name=crtendS.o)

SHIM_SRCS = src/gl/shim.c src/real_dlsym.c src/elfhacks.c
GL_SRCS = src/gl/inject_glx.cpp src/gl/inject_egl.cpp src/loaders/loader_glx.cpp src/loaders/loader_x11.cpp
# The GL lib statically links real_dlsym.c/elfhacks.c (like the stable
# libMangoHud_opengl.so) instead of resolving them from the shim at load
# time. As C files in a g++ link they must go through gcc objects: the
# g++ driver would otherwise treat them as C++ (elfhacks.c does not
# compile as C++), the same reason capture_emit.o exists below.
GL_C_SRCS = src/real_dlsym.c src/elfhacks.c
VK_SRCS = src/vk_layer.cpp
CAPTURE_EMIT_OBJ = capture_emit.o
CAPTURE_EMIT_OBJ_32 = capture_emit_32.o
REAL_DLSYM_OBJ = real_dlsym.o
ELFHACKS_OBJ = elfhacks.o
REAL_DLSYM_OBJ_32 = real_dlsym_32.o
ELFHACKS_OBJ_32 = elfhacks_32.o

.PHONY: all 64 32 clean

all: 64

64: $(SHIM) $(GL) $(VK)

32: $(SHIM_32) $(GL_32) $(VK_32)

$(SHIM): $(SHIM_SRCS) src/gl/gl.h src/real_dlsym.h include/elfhacks.h
	$(CC) $(SHARED_FLAGS) $(CFLAGS) $(INCLUDES) -o $@ $(SHIM_SRCS) $(LDLIBS)

$(GL): $(GL_SRCS) $(GL_C_SRCS) $(CAPTURE_EMIT_OBJ) $(REAL_DLSYM_OBJ) $(ELFHACKS_OBJ) src/gl/gl.h src/capture_emit.h src/real_dlsym.h include/elfhacks.h src/loaders/loader_glx.h src/loaders/loader_x11.h
	$(CXX) $(SHARED_FLAGS) $(CXXFLAGS) $(INCLUDES) -o $@ $(GL_SRCS) $(REAL_DLSYM_OBJ) $(ELFHACKS_OBJ) $(CAPTURE_EMIT_OBJ) $(LDLIBS)

$(REAL_DLSYM_OBJ): src/real_dlsym.c src/real_dlsym.h include/elfhacks.h
	$(CC) -fPIC $(CFLAGS) $(INCLUDES) -c src/real_dlsym.c -o $@

$(ELFHACKS_OBJ): src/elfhacks.c include/elfhacks.h
	$(CC) -fPIC $(CFLAGS) $(INCLUDES) -c src/elfhacks.c -o $@

$(VK): $(VK_SRCS) $(CAPTURE_EMIT_OBJ) src/capture_emit.h src/vk_dispatch_table.h
	$(CXX) $(SHARED_FLAGS) $(CXXFLAGS) $(INCLUDES) $(VK_INCLUDES) -o $@ $(VK_SRCS) $(CAPTURE_EMIT_OBJ) $(LDLIBS)

$(CAPTURE_EMIT_OBJ): src/capture_emit.c src/capture_emit.h
	$(CC) -fPIC $(CFLAGS) $(INCLUDES) -c src/capture_emit.c -o $@

$(SHIM_32): $(SHIM_SRCS) src/gl/gl.h src/real_dlsym.h include/elfhacks.h
	$(CC) $(SHARED_FLAGS) $(ARCH32_FLAGS) $(CFLAGS) $(INCLUDES) -o $@ $(SHIM_SRCS) $(CRTBEGIN_S_32) $(CRTEND_S_32) $(LDLIBS)

$(GL_32): $(GL_SRCS) $(GL_C_SRCS) $(CAPTURE_EMIT_OBJ_32) $(REAL_DLSYM_OBJ_32) $(ELFHACKS_OBJ_32) src/gl/gl.h src/capture_emit.h src/real_dlsym.h include/elfhacks.h src/loaders/loader_glx.h src/loaders/loader_x11.h
	$(CXX) $(SHARED_FLAGS) $(ARCH32_FLAGS) $(CXXFLAGS) $(INCLUDES) -o $@ $(GL_SRCS) $(REAL_DLSYM_OBJ_32) $(ELFHACKS_OBJ_32) $(CAPTURE_EMIT_OBJ_32) $(CRTBEGIN_S_32) $(CRTEND_S_32) $(LDLIBS)

$(REAL_DLSYM_OBJ_32): src/real_dlsym.c src/real_dlsym.h include/elfhacks.h
	$(CC) -m32 -fPIC $(CFLAGS) $(INCLUDES) -c src/real_dlsym.c -o $@

$(ELFHACKS_OBJ_32): src/elfhacks.c include/elfhacks.h
	$(CC) -m32 -fPIC $(CFLAGS) $(INCLUDES) -c src/elfhacks.c -o $@

$(VK_32): $(VK_SRCS) $(CAPTURE_EMIT_OBJ_32) src/capture_emit.h src/vk_dispatch_table.h
	$(CXX) $(SHARED_FLAGS) $(ARCH32_FLAGS) $(CXXFLAGS) $(INCLUDES) $(VK_INCLUDES) -o $@ $(VK_SRCS) $(CAPTURE_EMIT_OBJ_32) $(CRTBEGIN_S_32) $(CRTEND_S_32) $(LDLIBS)

$(CAPTURE_EMIT_OBJ_32): src/capture_emit.c src/capture_emit.h
	$(CC) -m32 -fPIC $(CFLAGS) $(INCLUDES) -c src/capture_emit.c -o $@

egl_damage_harness: tools/egl_damage_harness.c
	$(CC) -O2 -Wall $(CFLAGS) $(INCLUDES) -o $@ tools/egl_damage_harness.c -ldl

# Executable (not a shared lib): drop -nostartfiles from ARCH32_FLAGS, which
# would omit crt1.o/Scrt1.o and leave the binary without _start.
egl_damage_harness_32: tools/egl_damage_harness.c
	$(CC) -O2 -Wall $(CFLAGS) $(INCLUDES) $(filter-out -nostartfiles,$(ARCH32_FLAGS)) -o $@ tools/egl_damage_harness.c -L/usr/lib/i386-linux-gnu -ldl

clean:
	rm -f $(SHIM) $(GL) $(VK) $(SHIM_32) $(GL_32) $(VK_32) $(CAPTURE_EMIT_OBJ) $(CAPTURE_EMIT_OBJ_32) $(REAL_DLSYM_OBJ) $(ELFHACKS_OBJ) $(REAL_DLSYM_OBJ_32) $(ELFHACKS_OBJ_32) egl_damage_harness egl_damage_harness_32
