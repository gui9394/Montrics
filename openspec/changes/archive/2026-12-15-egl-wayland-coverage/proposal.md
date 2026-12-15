# Proposal

## Why

A camada atual (`daemon-frame-capture/`) hooka `eglSwapBuffers`, mas não hooka as
variantes EGL de troca com damage reportado (`eglSwapBuffersWithDamageKHR` e
`eglSwapBuffersWithDamageEXT`), que a Mesa deste host anuncia na plataforma
Wayland (`eglinfo -p wayland`: `EGL_KHR_swap_buffers_with_damage` e
`EGL_EXT_swap_buffers_with_damage`). Como a glvnd não exporta esses símbolos de
`libEGL.so.1`, todo aplicativo os obtém por `eglGetProcAddress` — o resolvedor
que a camada já interpõe — e a ausência do hook é uma **falha silenciosa**: a
chamada passa direto para a EGL real, nenhum datagrama é emitido e nenhum erro
aparece. Os jogos testados até agora emitiram porque usaram GLX/XWayland ou
`eglSwapBuffers` simples, o que não prova que nenhum aplicativo Wayland use
damage swap; a validação desta change, portanto, não pode depender de jogo
instalado.

## What Changes

- Interpor `eglSwapBuffersWithDamageKHR` e `eglSwapBuffersWithDamageEXT` na
  camada GL: cada chamada interceptada emite exatamente um datagrama
  (`{pid, seq, t_ns}`) quando o opt-in `MONTRICS_CAPTURE_GL_ENABLE=1` está
  ativo (e `MONTRICS_CAPTURE_GL_DISABLE`, quando presente, prevalece) e depois
  encaminha a chamada — inclusive os retângulos de damage — para a função real
  resolvida por `eglGetProcAddress`, sem alterar o resultado.
- Integrar as duas variantes aos três pontos de amarração existentes:
  `daemon-frame-capture/src/gl/gl.h` (declarações), `inject_egl.cpp`
  (implementação dos hooks e inclusão em `name_to_funcptr_map`, consumida pelo
  hook de `eglGetProcAddress` via `mangohud_find_egl_ptr`) e `shim.c`
  (export/forwarding e tabela `hooks[]`).
- Endurecer os hooks EGL existentes contra `pfn_*` nulo: quando a função real
  não puder ser resolvida, o hook retorna o valor de falha do entry point
  (`EGL_FALSE`/`EGL_NO_DISPLAY`) sem emitir datagrama e sem derrubar o processo
  hospedeiro — hoje os hooks EGL desreferenciam `pfn_*` sem checagem, ao
  contrário dos hooks GLX.
- Nova ferramenta de validação sem jogo: harness EGL/Wayland mínimo em C
  (`daemon-frame-capture/tools/egl_damage_harness.c`) que se liga a
  `libEGL.so.1` e `libwayland-client.so.0` via `dlopen`/`dlsym` com protótipos
  próprios (este host não tem `libegl-dev`/`libwayland-dev`, seguindo o estilo
  do próprio `gl.h` da camada), cria display Wayland, surface e context reais,
  resolve e chama as duas variantes de damage um número fixo de vezes; o
  `tools/capture_frames.py` existente conta os datagramas e o resultado é
  comparado ao esperado (1 por chamada, `seq` contínuo, zero com opt-out).
  Alvos de build 64 e 32 bits no `Makefile` e procedimento manual com
  `es2gears_wayland` (já instalado no host) para sanidade ponta a ponta do
  caminho EGL/Wayland.
- Deltas na spec `frame-capture-layer`: as variantes com damage passam a
  constar na cobertura de trocas e no resolvedor, e um requisito novo fixa o
  comportamento observável quando a função real EGL não é resolvida.

**Fora de escopo (explícito):** reescrever/remover `opengl-telemetry-shim/` ou
o `README.md` antigo (remoção futura já decidida pelo usuário); alterar
`vulkan_layer/`, a layer Vulkan de `daemon-frame-capture/`, firmware,
`config.yml` do usuário ou o wrapper `montrics-capture-gl`; suporte a damage em
GLX (não existe entry point padrão de swap com damage em GLX/Mesa — a variante
OML com MSC já é hookada e aplicativos EGL sob XWayland usam o caminho EGL já
coberto); instalar pacotes de desenvolvimento do sistema; usar jogos instalados
como única prova de validação.

## Capabilities

### New Capabilities

- Nenhuma.

### Modified Capabilities

- `frame-capture-layer`: a cobertura de trocas de buffer passa a incluir
  `eglSwapBuffersWithDamageKHR` e `eglSwapBuffersWithDamageEXT` (na emissão de
  um datagrama por quadro e na cobertura de trocas/resolvedores), e um novo
  requisito fixa o encaminhamento seguro quando o entry point EGL real não é
  resolvido (sem crash, sem emissão, valor de falha retornado).

## Impact

- **Código nativo:** `daemon-frame-capture/src/gl/gl.h` (2 declarações),
  `daemon-frame-capture/src/gl/inject_egl.cpp` (2 hooks + null guards em todos
  os hooks EGL + mapa de 7→9 entradas), `daemon-frame-capture/src/gl/shim.c`
  (2 forwards + tabela `hooks[]`); nova ferramenta
  `daemon-frame-capture/tools/egl_damage_harness.c` e alvos no
  `daemon-frame-capture/Makefile`; atualização pontual das linhas de
  proveniência em `daemon-frame-capture/README.md` e registro da validação em
  `daemon-frame-capture/ACCEPTANCE.md`.
- **Compatibilidade:** sem mudança breaking — payload, porta, variáveis de
  opt-in, manifestos, caminhos de instalação e wrapper permanecem idênticos;
  aplicativos que não usam damage não observam diferença (os hooks novos só
  retornam o encaminhamento da função real).
- **Daemon:** nenhuma alteração (o provedor `frame_udp` já aceita o payload
  inalterado).
- **Validação:** sem dependência de jogos; o harness exercita resolução por
  `eglGetProcAddress` e chamadas reais das duas variantes em 64 bits; a
  variante de 32 bits fica limitada a build (este host não tem runtime EGL
  i386), registrada como passo manual no `BUILD32.md`/`ACCEPTANCE.md`.
