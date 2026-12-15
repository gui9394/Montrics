status: ok

# Build 32 bits — dependências obtidas e resultado

Caminho usado: **host** (pacotes i386/multilib instalados no host).
O caminho Flatpak (`flatpak run --devel org.freedesktop.Sdk//25.08` com
`org.freedesktop.Sdk.Compat.i386//25.08`, ambos já instalados no host) não
precisou ser usado, porque a instalação no host funcionou.

## Host

Este host é **Ubuntu 26.04 LTS** (`amd64`), não Fedora — por isso os pacotes
equivalentes aos citados na task/design D15 (`glibc-devel.i686`,
`libstdc++-devel.i686` via `dnf`) foram obtidos via `apt` na forma
`gcc-multilib` / `g++-multilib` (que puxam `libc6-dev-i386`,
`lib32gcc-15-dev` e `lib32stdc++-15-dev`).

## Probe (antes da instalação)

```sh
echo 'int main(){return 0;}' > /tmp/probe32.c
gcc -m32 /tmp/probe32.c -o /tmp/probe32
# /usr/bin/x86_64-linux-gnu-ld.bfd: cannot find Scrt1.o: No such file or directory
# /usr/bin/x86_64-linux-gnu-ld.bfd: cannot find crti.o: No such file or directory
# /usr/bin/x86_64-linux-gnu-ld.bfd: cannot find -lgcc: No such file or directory
# /usr/bin/x86_64-linux-gnu-ld.bfd: cannot find libgcc_s.so.1: No such file or directory
# collect2: error: ld returned 1 exit status   (exit 1; idem para g++ -m32, faltando -lstdc++/-lm 32 bits)
ls /usr/lib/i386-linux-gnu   # No such file or directory
```

## O que foi instalado

```sh
sudo apt-get install -y gcc-multilib g++-multilib
# 1ª tentativa falhou (exit 100): índice stale — 404 em
# libc6-i386/libc6-dev-i386/libc6-x32/libc6-dev-x32 2.43-2ubuntu2.7 no security.ubuntu.com
sudo apt-get update
sudo apt-get install -y gcc-multilib g++-multilib   # exit 0
```

Pacotes principais efetivamente instalados (versões via `dpkg-query -W`):

```text
gcc-multilib        4:15.2.0-5ubuntu1
g++-multilib        4:15.2.0-5ubuntu1
libc6-dev-i386      2.43-2ubuntu2.8
libc6-i386          2.43-2ubuntu2.8
lib32gcc-15-dev     15.2.0-16ubuntu1
lib32stdc++-15-dev  15.2.0-16ubuntu1
lib32stdc++6        16-20260322-1ubuntu1.1
```

(mais as dependências `lib32*`/`libx32*` puxadas por eles; `gcc` é
`15.2.0-16ubuntu1`). Depois disso o probe `gcc -m32`/`g++ -m32` passou e
`/usr/lib/i386-linux-gnu` passou a existir.

## Alvos no Makefile

`make -C daemon-frame-capture 32` produz, com
`ARCH32_FLAGS = -m32 -nostartfiles -L/usr/lib/i386-linux-gnu` mais os mesmos
`-fPIC -shared -O2 -Wall`, `-DHAVE_X11`, `-Isrc -Iinclude`, `-ldl -lpthread`
do alvo 64 (e `-I/usr/local/include` no Vulkan):

- `libmontrics_capture_shim_32.so` — `src/gl/shim.c src/real_dlsym.c src/elfhacks.c`
- `libmontrics_capture_gl_32.so` — `src/gl/inject_glx.cpp src/gl/inject_egl.cpp
  src/loaders/loader_glx.cpp src/loaders/loader_x11.cpp` + `capture_emit_32.o`
  (`capture_emit.c` compilado com `gcc -m32 -fPIC`, separado do objeto 64 bits)
- `libmontrics_capture_vk_32.so` — `src/vk_layer.cpp` + `capture_emit_32.o`

Ajuste necessário: `-nostartfiles` omite `crtbeginS.o`/`crtendS.o`, que
definem `__dso_handle` (exigido pelos inicializadores estáticos C++;
sem isso o link de `libmontrics_capture_gl_32.so` falha com
`undefined reference to '__dso_handle'` / `relocation R_386_GOTOFF against
undefined hidden symbol '__dso_handle'`). Os três links 32 bits incluem
explicitamente `$(CC) -m32 -print-file-name=crtbeginS.o` e `crtendS.o`
(variáveis `CRTBEGIN_S_32`/`CRTEND_S_32`), mantendo as flags exigidas.
O alvo `64` não foi alterado.

## Comandos e resultado

```sh
make -C daemon-frame-capture 32
# exit 0
file daemon-frame-capture/libmontrics_capture_shim_32.so \
     daemon-frame-capture/libmontrics_capture_gl_32.so \
     daemon-frame-capture/libmontrics_capture_vk_32.so
# libmontrics_capture_shim_32.so: ELF 32-bit LSB shared object, Intel 80386, ...
# libmontrics_capture_gl_32.so:   ELF 32-bit LSB shared object, Intel 80386, ...
# libmontrics_capture_vk_32.so:   ELF 32-bit LSB shared object, Intel 80386, ...

make -C daemon-frame-capture 64   # exit 0; três artefatos ELF 64-bit intactos
```
