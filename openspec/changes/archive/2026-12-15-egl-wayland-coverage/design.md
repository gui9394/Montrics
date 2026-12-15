# Design

## Context

Ver `proposal.md` — Why. Estado verificado no host que molda a abordagem:

- **Nomes confirmados, não inventados**: `eglinfo -p wayland` (Mesa, EGL 1.5)
  anuncia `EGL_KHR_swap_buffers_with_damage` e `EGL_EXT_swap_buffers_with_damage`.
  Os entry points `eglSwapBuffersWithDamageKHR`/`EXT` têm a mesma ABI
  (`(EGLDisplay, EGLSurface, EGLint *rects, EGLint n_rects)`, retornando
  `EGLBoolean`); a única diferença de assinatura é o `const` nos retângulos na
  variante EXT. Não há outra variante EGL padrão de swap com damage relevante
  para Wayland/Mesa (`EGL_NOK_swap_region*` é legado Nokia, fora do alvo).
- **Rota de resolução**: `libEGL.so.1` (glvnd) **não** exporta
  `eglSwapBuffersWithDamageKHR`/`EXT` (verificado por `nm -D`); aplicativos só
  obtêm esses entry points via `eglGetProcAddress`. A camada já interpõe
  `eglGetProcAddress` (shim → `inject_egl.cpp` → `mangohud_find_egl_ptr` sobre
  `name_to_funcptr_map`), então basta acrescentar os nomes ao mapa e implementar
  os hooks — sem novo mecanismo de interposição.
- **Base upstream**: MangoHud stable v0.8.4 também **não** hooka damage
  (verificado na cópia local em
  `/var/home/paulo/montrics-spike/src/MangoHud-stable`, mapa de 7 entradas
  igual ao nosso). Os hooks de damage são extensão Montrics escrita no estilo
  do arquivo existente; o aviso de licença/alteração do `inject_egl.cpp` é
  estendido, não substituído (requisito de preservação de licenças).
- **Assimetria atual de robustez**: os hooks GLX checam `pfn_*`/loader antes de
  encaminhar (ex.: `glXSwapBuffersMscOML` retorna `-1` sem emitir quando o
  loader não resolve); os hooks EGL em `inject_egl.cpp` desreferenciam
  `pfn_*` sem checagem — crash latente se `get_egl_proc_address` falhar
  (processo sem libEGL carregada, por exemplo).
- **Ambiente de validação**: sessão Wayland ativa
  (`XDG_RUNTIME_DIR=/run/user/1000`, `WAYLAND_DISPLAY=wayland-0`), Mesa com
  damage em Wayland, `es2gears_wayland` instalado. O host de desenvolvimento
  **não** tem `libegl-dev`/`libwayland-dev` (sem headers) nem runtime EGL
  i386; o build de 32 bits já existe (`Makefile`, `BUILD32.md`).

## Goals / Non-Goals

**Goals:**

- Todo swap EGL — com ou sem damage, em Wayland nativo ou XWayland — resulta em
  exatamente um datagrama por chamada interceptada, com encaminhamento real
  intacto.
- Hooks EGL que não derrubam o processo hospedeiro quando a função real não
  resolve.
- Validação reproduzível sem depender de nenhum jogo instalado, exercitando
  resolução por `eglGetProcAddress` e chamadas reais em display Wayland.

**Non-Goals:**

- Damage em GLX (não existe entry point padrão; a variante OML com MSC já é
  hookada).
- Variante ANGLE de swap com damage (`eglStreamPostD3DTextureANGLE` e afins) —
  ANGLE não está presente neste host Linux/Mesa.
- Alterar payload, portas, variáveis de opt-in, manifestos, caminhos de
  instalação ou o wrapper `montrics-capture-gl`.
- Tornar o harness uma suíte de testes automatizada em CI (sem Wayland
  garantido); ele é uma ferramenta de validação executável em segundos numa
  sessão Wayland.

## Decisions

### D1: Hookar KHR e EXT com emit-uma-vez-antes-de-encaminhar

Mesma semântica de `eglSwapBuffers` e de `glXSwapBuffersMscOML`: quando
`MONTRICS_CAPTURE_GL_ENABLE=1` (e sem `MONTRICS_CAPTURE_GL_DISABLE`), o hook
chama `montrics_capture_emit()` exatamente uma vez e depois encaminha os
argumentos inalterados (inclusive `rects`/`n_rects`) para a função real obtida
por `get_egl_proc_address("<nome>")`. Emissão por **chamada interceptada**, não
por sucesso da função real — consistente com o comportamento já especificado
do `eglSwapBuffers`. Alternativa (emitir só após `EGL_TRUE` da função real)
rejeitada: mudaria a semântica dos hooks existentes e não é observável como
melhoria (o quadro submetido ao compositor é o critério da camada).

### D2: Resolução da função real via `get_egl_proc_address`

`get_egl_proc_address` já resolve por `eglGetProcAddress` real (elfhacks sobre
`libEGL.so.*`/`libEGL_mesa.so.*`) com fallback para `get_proc_address`; é o
mesmo caminho que resolve `eglSwapBuffers` hoje. Como a glvnd não exporta os
símbolos de damage, qualquer outra rota (ex.: `dlsym` direto) devolveria `NULL`
— a resolução via `eglGetProcAddress` do driver é a única correta. Os nomes
entram em `name_to_funcptr_map` (7→9) e na tabela `hooks[]` do `shim.c`, e o
shim ganha `CREATE_FWD` para os dois entry points: hoje é redundante (ninguém
linka esses símbolos diretamente) e cobre o caso de link direto caso a glvnd
venha a exportá-los.

### D3: Null guards uniformes nos hooks EGL, espelhando o padrão GLX

Cada hook EGL resolve o `pfn_*` lazy e, se continuar nulo, retorna o valor de
falha do entry point sem emitir e sem chamar nada: `EGL_FALSE` (0) para
retornos booleanos (`eglSwapBuffers`, `eglDestroyContext`, `eglTerminate`, os
dois de damage) e `EGL_NO_DISPLAY` (`NULL`) para handles
(`eglGetDisplay`, `eglGetPlatformDisplay`, `eglGetPlatformDisplayEXT`). Sem
emissão quando não há encaminhamento — o quadro não foi apresentado. O próprio
hook `eglGetProcAddress` não precisa de guarda: ele é o resolvedor e já cai em
`get_proc_address`. Alternativa (emitir mesmo sem função real) rejeitada:
contaria quadros que não existiram.

### D4: Harness standalone via `dlopen`, sem headers de desenvolvimento

`tools/egl_damage_harness.c` declara seus próprios protótipos (estilo do
`gl.h` da camada: `void *` para handles/opacos) e se liga a `libEGL.so.1` e
`libwayland-client.so.0` por `dlopen`/`dlsym`: conecta `wl_display_connect`,
obtém `wl_compositor` pelo registry (roundtrip manual de listener) e cria
`wl_surface`; via `eglGetProcAddress` (interposto pela camada quando o shim
está carregado) obtém `eglSwapBuffersWithDamageKHR`/`EXT`, cria display EGL,
config `EGL_PBUFFER_BIT`, context GLES2 e superfície pbuffer e chama cada
variante `N` vezes (`N` fixo, ex. 32) com um retângulo; imprime quantas
chamadas retornaram `EGL_TRUE`. O harness usa pbuffer, não window surface:
sem xdg_shell, `eglMakeCurrent` numa `wl_egl_window` não mapeada trava nesta
Mesa/sessão; a janela Wayland real fica coberta pela sanidade com
`es2gears_wayland` em D5. O critério do harness é a emissão por chamada
interceptada (D1), não o mapeamento visual.

### D5: Validação em três camadas, sem jogos

1. **Automatizável em segundos** (checagem de task): build 64/32 do harness +
   dos `.so`; `nm -D` confirma os novos símbolos no shim.
2. **Manual reproduzível** (aceite em sessão Wayland): `capture_frames.py
   --port 9881` ao fundo + harness com `LD_PRELOAD=shim` e
   `MONTRICS_CAPTURE_GL_ENABLE=1` → exatamente `N + N` datagramas, `seq`
   contínuo, `pid` do harness; com `MONTRICS_CAPTURE_GL_DISABLE=1` → zero;
   sem `LD_PRELOAD` → zero (funções reais direto). Registrado no
   `ACCEPTANCE.md`.
3. **Sanidade ponta a ponta real**: `es2gears_wayland` sob o shim valida o
   caminho EGL/Wayland com aplicativo real (usa `eglSwapBuffers` simples).
   A variante 32 bits fica limitada a build no host atual (sem runtime EGL
   i386); executá-la é passo manual documentado, com resultado registrado em
   `BUILD32.md`/`ACCEPTANCE.md`.

## Premissas registradas

- Incluir o harness no repositório (`tools/`) é a estratégia de validação
  escolhida — o pedido autoriza "cliente/harness mínimo" como alternativa a
  procedimento manual, e o manual sozinho não exercita resolução por
  `eglGetProcAddress` nem os hooks de forma reproduzível.
- Damage em GLX fica fora: sem entry point padrão na Mesa, a lacuna real é
  EGL/Wayland; a variante OML já coberta atende GLX.

## Risks / Trade-offs

- [Compositor pode não mapear surface sem papel xdg_shell no harness] → o
  critério do harness é emissão por chamada + código de retorno reportado; a
  sanidade visual/end-to-end fica com `es2gears_wayland` (D5).
- [Mesa devolve entry points de damage mesmo em plataformas sem a extensão] →
  inofensivo: o hook só encaminha; a emissão segue o opt-in.
- [Processo pode chamar damage swap por via não coberta (ex.: tabela interna
  do driver)] → igual ao risco já aceito para `eglSwapBuffers` na arquitetura
  de interposição; nenhuma camada LD_PRELOAD garante cobertura absoluta.
- [Falta de runtime EGL i386 no host deixa a variante 32 bits sem execução
  local] → build obrigatório (checagem de task), execução manual documentada;
  o caminho de código 32 bits é idêntico ao de 64 (mesma fonte, compilação
  `-m32`).
- [Hooks de damage podem atrapalhar aplicativos que fazem múltiplas trocas
  por quadro] → não piora: já é o contrato para `eglSwapBuffers` (um datagrama
  por chamada interceptada), e o agregador do daemon lida com `seq` contínuo.

## Migration Plan

- Reconstruir com `make -C daemon-frame-capture 64 32` e reinstalar com
  `install.sh --install-only` (sem mudança de caminhos, manifestos ou
  wrapper); aplicativos em execução só passam a usar os hooks novos ao
  reiniciar.
- Rollback: rebuild do commit anterior; nenhum formato de dado ou estado
  persistente muda.
