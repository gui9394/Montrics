# Proposal

## Why

Jogos OpenGL (GLX/EGL) não alimentam o monitor de frames: só a camada implícita Vulkan mede `fps_out`, `ft_out` e 1% low, e ela depende do loader Vulkan, que não existe para OpenGL. Como o jogo do usuário roda no Steam Flatpak e o daemon já consome o payload canônico em `127.0.0.1:9881` sem saber a origem, falta apenas um emissor para processos OpenGL — e a injeção precisa ser por processo, via `LD_PRELOAD`, com ativação por jogo.

## What Changes

- Novo `vulkan_layer/gl_montrics_shim.c` (colocação temporária na pasta da camada Vulkan; migração para diretório próprio fica para depois): shim `LD_PRELOAD` que intercepta `glXSwapBuffers`, `glXSwapBuffersWithDamageKHR/EXT`, `eglSwapBuffers`, `eglSwapBuffersWithDamageKHR/EXT`, os resolvedores `glXGetProcAddress`/`glXGetProcAddressARB`/`eglGetProcAddress` e `SDL_GL_SwapWindow` (SDL/FNA3D resolvem o swap dinamicamente; o hook público da SDL evita interpor `dlsym`, que quebrava a cadeia do Steam runtime), emitindo o mesmo JSON canônico da camada Vulkan via UDP.
- Núcleo de medição copiado da camada Vulkan (janela de 1 s, descarte por gap acima de 250 ms, 1% low por ordenação dos maiores frametimes, formatação decimal independente de locale). OpenGL reporta `fps_app = fps_out`, `fps_app_min = fps_out_min` e `fg_active = false`, pois não há sinal observável de Frame Generation nem taxa da engine separada.
- Novo wrapper `vulkan_layer/montrics-gl`: prepende `$HOME/.local/lib/montrics/$LIB/libmontrics_gl.so` ao `LD_PRELOAD` preservando o valor existente (overlay do Steam, outros preloads) e exporta `MONTRICS_GL_ENABLE=1`; o shim só emite com essa variável, para que um preload global acidental não gere telemetria.
- `vulkan_layer/Makefile` passa a compilar `montrics_gl.so` e `montrics_gl_32.so`; `vulkan_layer/install.sh` instala as bibliotecas e o wrapper no host e no diretório do app Steam Flatpak (`~/.var/app/com.valvesoftware.Steam/.local/...`, que o sandbox enxerga como `$HOME/.local/...`) e imprime a launch option por jogo.
- `README.md` documenta a launch option (`/<home>/.local/bin/montrics-gl %command%`) e as variáveis de runtime `MONTRICS_GL_ENABLE`, `MONTRICS_GL_DEBUG` e `MONTRICS_LAYER_PORT`.
- Sem mudança em `service/`, `firmware/` ou `layouts/`, e sem mudança incompatível: a telemetria OpenGL é opt-in por jogo e o provedor `vulkan_frame` continua aceitando o mesmo payload.

**Fora de escopo:** extensão Flatpak (`org.freedesktop.Platform.VulkanLayer.*`), override global de `LD_PRELOAD` via `flatpak override`, gate por `SteamGameId`/`SteamAppId`, allow/deny list ou PID/`comm` no payload, atribuição de origem entre emissores simultâneos, diferenciação `fps_app` vs `fps_out` e detecção de Frame Generation em OpenGL, extração de núcleo compartilhado entre a camada Vulkan e o shim, migração dos arquivos para um diretório próprio, `glXSwapBuffersMscOML`, WGL/Windows, Wine/Proton, e qualquer mudança em `service/`, `firmware/` ou `layouts/` (inclusive renomear o tipo de monitor `vulkan_frame`).

## Capabilities

### New Capabilities

- `opengl-telemetry-shim`: captação de telemetria de quadros (FPS, 1% low e frametime de saída) de processos OpenGL via `LD_PRELOAD`, emitindo o payload canônico do monitor de frames por UDP com opt-in por processo.

### Modified Capabilities

Nenhuma. O provedor `vulkan_frame` já escuta qualquer pacote JSON com o schema canônico em `127.0.0.1:9881` e não distingue a origem, então nenhum requisito de `telemetry-collection` muda.

## Impact

- `vulkan_layer/gl_montrics_shim.c` (novo), `vulkan_layer/montrics-gl` (novo), `vulkan_layer/Makefile`, `vulkan_layer/install.sh`, `README.md`.
- Artefatos instalados: `~/.local/lib/montrics/lib/{x86_64-linux-gnu,i386-linux-gnu}/libmontrics_gl.so` e `~/.local/bin/montrics-gl` no host e no app dir do Steam Flatpak.
- Runtime: UDP `127.0.0.1:9881` (ou `MONTRICS_LAYER_PORT`); log de diagnóstico em `~/montrics_gl.log` apenas com `MONTRICS_GL_DEBUG=1`.
- Dependência de ativação: launch option por jogo no Steam (o wrapper não fica no `PATH` do sandbox e o cliente SteamRT3 já substituiu `LD_PRELOAD` em vez de anexar).
- Riscos: ordem do `gameoverlayrenderer.so` do Steam, engines que resolvem o swap fora de SDL/GLX/EGL, e último pacote vencendo quando um emissor Vulkan e um OpenGL publicam juntos.
