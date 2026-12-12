# Design

## Context

O daemon já consome o payload canônico em `127.0.0.1:9881` sem distinguir a origem, então o trabalho é só o emissor. Ver `proposal.md` - Why para a motivação e `specs/opengl-telemetry-shim/spec.md` para os requisitos.

Restrições verificadas nesta máquina que moldam o approach:

- OpenGL/GLVND não tem loader com manifesto nem encadeamento de camadas; a injeção tem que ser por `LD_PRELOAD`.
- No sandbox do Steam Flatpak, `$HOME/.local` é o mesmo inode de `~/.var/app/com.valvesoftware.Steam/.local`; o `install.sh` já explora isso para a camada Vulkan.
- O `_v2-entry-point` do Steam Linux Runtime (sniper e soldier) salva `LD_PRELOAD`, faz `unset` e repassa `--env-if-host=LD_PRELOAD=...` e `--ld-preloads=...` ao pressure-vessel: preload definido antes do jogo sobrevive ao container.
- `LD_PRELOAD` aceita o token `$LIB`, e o caminho `/.../$LIB/...` resolve para a arquitetura do processo carregado (testado no sandbox com uma biblioteca de 32 e 64 bits do mesmo diretório).
- O wrapper de um eventual diretório de extensão não entra no `PATH` do sandbox (`/app/bin:/app/utils/bin:/usr/bin`), e o cliente SteamRT3 já substituiu `LD_PRELOAD` e `PATH` em vez de anexar (corrigido no beta de 25/09/2026, com recomendação de launch options por jogo).
- `libSDL2` do TowerFall importa apenas `dlopen`/`dlsym` e resolve `glXSwapBuffers` por `glXGetProcAddressARB`; `libFNA3D` chama `SDL_GL_SwapWindow`/`SDL_GL_GetProcAddress`. Poly Bridge importa `glXSwapBuffers` direto e também `glXGetProcAddress`/`ARB`.

## Goals / Non-Goals

**Goals:**

- Medir FPS de saída, frametime e 1% low de processos OpenGL com o mesmo algoritmo e o mesmo payload da camada Vulkan.
- Funcionar com engines que resolvem a troca de buffers dinamicamente, não só com as que chamam o símbolo exportado.
- Manter `service/`, `firmware/` e `layouts/` intocados e a ativação restrita ao processo do jogo.

**Non-Goals:**

- Extensão Flatpak, override global de `LD_PRELOAD`, gate por marcador do Steam ou atribuição de origem entre emissores.
- Diferenciar taxa da engine da taxa de saída ou detectar Frame Generation em OpenGL.
- Compartilhar o núcleo de medição com a camada Vulkan ou mover os arquivos GL para um diretório próprio neste corte.

## Decisions

### 1. Injeção por wrapper, ativada por launch option

`vulkan_layer/montrics-gl` prepende `$HOME/.local/lib/montrics/$LIB/libmontrics_gl.so` ao `LD_PRELOAD` preservando o valor existente, exporta `MONTRICS_GL_ENABLE=1` e faz `exec "$@"`. A launch option por jogo usa o caminho absoluto `/<home>/.local/bin/montrics-gl %command%`.

- **Por quê:** é o único caminho determinístico — o wrapper não depende do `PATH` do sandbox nem do comportamento do SteamRT3 com `LD_PRELOAD`, e o blast radius fica restrito ao jogo (o cliente Steam e o CEF não recebem o shim).
- **Alternativas descartadas:** (a) `flatpak override --user --env=LD_PRELOAD=...` — preload no cliente inteiro, precisa de gate por marcador e está exposto ao bug do SteamRT3; (b) extensão Flatpak — resolve entrega, não ativação, e acopla o build ao branch do runtime; (c) `MANGOHUD`-style `mangohud %command%` — exige wrapper no `PATH`, que o sandbox não oferece.
- O shim exige `MONTRICS_GL_ENABLE=1` para emitir, para que um preload global acidental não produza telemetria.

### 2. Hook de SDL_GL_SwapWindow, sem interposer de dlsym

O shim intercepta os símbolos exportados (`glXSwapBuffers`, `glXSwapBuffersWithDamageKHR/EXT`, `eglSwapBuffers`, `eglSwapBuffersWithDamageKHR/EXT`), os resolvedores `glXGetProcAddress`/`glXGetProcAddressARB`/`eglGetProcAddress` e `SDL_GL_SwapWindow`. Não há interposer de `dlsym`: ele era carregado no `reaper` e na cadeia do Steam runtime e derrubava o TowerFall (o jogo iniciava e parava em ~4 s; com um wrapper no-op ele rodava). O hook da SDL cobre SDL/FNA3D sem tocar na cadeia; um `__thread` de supressão evita contar duas vezes a troca GLX/EGL interna.

- **Por quê:** SDL/FNA3D resolvem o swap por `dlsym`/`glXGetProcAddress`, mas o hook público `SDL_GL_SwapWindow` mede o quadro sem interpor `dlsym`, que a cadeia do Steam Runtime não tolera.
- **Alternativas descartadas:** (a) interposer de `dlsym` — quebrava a cadeia do Steam (evidência); (b) hook só dos símbolos GLX/EGL — SDL usa ponteiros reais e não seria medido; (c) hook de `SDL_GL_SwapWindow` + símbolos diretos — escolhido.
- **Custo:** engines que obtêm o swap por `dlsym` sem usar SDL não são medidas; fora do escopo desta change.

### 3. Caminho multiarch com `$LIB`

A instalação grava `~/.local/lib/montrics/lib/x86_64-linux-gnu/libmontrics_gl.so` e `~/.local/lib/montrics/lib/i386-linux-gnu/libmontrics_gl.so`; o wrapper referencia o diretório com o token literal `$LIB`, expandido pelo carregador dinâmico do processo do jogo.

- **Por quê:** um único valor de `LD_PRELOAD` cobre 32 e 64 bits, e a escolha é feita pelo carregador do jogo (o shell do wrapper é sempre 64 bits).
- **Alternativas descartadas:** (a) dois caminhos explícitos no `LD_PRELOAD` — o carregador reclama de ELF class errada em todo processo; (b) `uname -m`/`getconf LONG_BIT` no wrapper — descreve o shell, não o jogo; (c) layout `lib64` do host — irrelevante, o jogo roda no runtime Debian-based do Steam.
- A instalação grava o mesmo layout no host e no app dir do Flatpak, como a camada Vulkan, porque o container do jogo pode enxergar qualquer um dos dois `$HOME`.

### 4. Núcleo de medição copiado da camada Vulkan

O shim copia janela de 1 s, descarte por gap acima de 250 ms, 1% low por ordenação dos maiores frametimes e formatação decimal independente de locale.

- **Por quê:** paridade de resultado hoje sem tocar na camada Vulkan, que acabou de ser ajustada.
- **Alternativas descartadas:** (a) header compartilhado agora — mexe no build e no fonte da camada em produção antes de o shim provar; (b) reimplementar do zero — convida divergência silenciosa.
- A cópia é temporária; a extração do núcleo e a migração para um diretório próprio ficam para uma change posterior.

### 5. Semântica de saída única para OpenGL

`fps_app = fps_out`, `fps_app_min = fps_out_min` e `fg_active = false` em todo pacote. Os layouts só exibem as linhas de `fps_app`/`fps_app_min` sob `condition: frame.fg_active`, então a UI mostra um FPS e um 1% low.

- **Por quê:** não existe sinal observável de Frame Generation nem de taxa da engine em OpenGL sem instrumentar o loop do jogo.
- **Alternativa descartada:** omitir as chaves de app — o provedor as zeraria e o contrato de schema entre amostra e estado zerado ficaria assimétrico.

### 6. Nenhuma mudança no daemon

Porta `127.0.0.1:9881`, variável `MONTRICS_LAYER_PORT` e tipo de monitor `vulkan_frame` permanecem como estão; o provedor já aceita qualquer emissor com o schema canônico.

- **Por quê:** o problema é de origem, não de processamento.
- **Alternativas descartadas:** renomear o tipo para algo neutro ou adicionar alias — custo de migração de config sem ganho neste corte.

### 7. Colocação temporária na pasta da camada Vulkan

`gl_montrics_shim.c`, `montrics-gl` e os alvos de build ficam em `vulkan_layer/`, com `install.sh` instalando os dois conjuntos (Vulkan e OpenGL).

- **Por quê:** decisão do usuário para o primeiro corte; evita um diretório novo antes de o shim provar.
- **Custo aceito:** o nome da pasta deixa de descrever o conteúdo, e a migração futura mexe em `install.sh`, `Makefile` e README.

## Risks / Trade-offs

- [O `gameoverlayrenderer.so` do Steam é prependido ao `LD_PRELOAD` e pode interceptar o swap antes do shim] → o wrapper prepende o shim; o log de diagnóstico registra a instalação de cada hook e a primeira chamada de swap, então a falha fica visível no teste do TowerFall. Se o overlay bypassing persistir, o próximo ponto é ajustar a ordem do preload/hook SDL.
- [Engines que resolvem o swap por `dlsym` sem usar SDL não são medidas] → fora de escopo; adicionar um resolvedor específico se aparecer.
- [Engines que trocam por caminhos fora de GLX/EGL (`glXSwapBuffersMscOML`, DRM direto)] → fora de escopo e documentado.
- [Vulkan e OpenGL publicando juntos: o último pacote vence] → fechar um dos emissores durante o teste; atribuição de origem fica fora de escopo.
- [SteamRT3 voltar a substituir `LD_PRELOAD`] → a launch option por jogo continua funcionando; o override global, que é o caminho exposto, permanece fora de escopo.
- [Build de 32 bits exige `gcc-multilib`] → compilar no DevContainer, como a camada Vulkan (`install.sh --build-only`).
- [SDL carregado com `RTLD_LOCAL` não ser achado por `RTLD_NEXT`] → fallback `dlopen("libSDL2-2.0.so.0", RTLD_NOLOAD)`; validado no TowerFall.

## Migration Plan

1. Implementar `gl_montrics_shim.c`, `montrics-gl`, os alvos no `Makefile` e a instalação no `install.sh` (host e app dir do Flatpak).
2. Compilar no DevContainer (`./vulkan_layer/install.sh --build-only`) e instalar no host (`--install-only`).
3. Configurar a launch option do TowerFall (`/<home>/.local/bin/montrics-gl %command%`) e validar com `MONTRICS_GL_DEBUG=1` e o daemon rodando.
4. Regressão: CS2 (Vulkan) continua emitindo pela camada; sem jogo em execução, `_status.frame` continua `false`.
5. Rollback: remover a launch option. Nenhum estado global é alterado — a instalação é só arquivos em `~/.local`.
6. Migração futura: mover os arquivos OpenGL para um diretório próprio e extrair o núcleo compartilhado com a camada Vulkan.
