# Design

## Context

Ver `proposal.md` — Why. Estado e restrições que moldam a abordagem:

- **Camada atual (`vulkan_layer/`)**: layer Vulkan + shim GL próprios, que calculam
  as métricas no próprio processo e publicam o payload canônico de sete chaves
  por janela de 1 s em `127.0.0.1:9881`, ativados por `MONTRICS_LAYER_ENABLE` /
  `MONTRICS_GL_ENABLE`. O shim atual, por spec, **não** interpõe `dlsym`.
- **Daemon**: `VulkanFrameProvider` (`type: vulkan_frame`) faz uma leitura com
  timeout de 0,5 s e devolve uma amostra por pacote; `ComponentMonitor.listening`
  (`acquire_pause = 0.0`, `idle_timeout = 2.0`) publica o snapshot e zera
  silenciosamente por inatividade.
- **Base escolhida**: MangoHud stable v0.8.4 (tag `v0.8.4`, commit
  `992103e4fb744897826de04ea00a2f71e7018214`), fonte em
  `/var/home/paulo/montrics-spike/src/MangoHud-stable`, recomendada pela spike
  `mangohud-udp-client-spike` por cobrir GL e Vulkan. A base é composta por três
  bibliotecas: `libMangoHud_shim.so` (`src/gl/shim.c` + `real_dlsym.c` +
  `elfhacks.c`; interpose `dlsym`/`dlerror`, faz forwarding dos entry points de
  troca e carrega a biblioteca adjacente), `libMangoHud_opengl.so`
  (`gl/inject_glx.cpp` + `gl/inject_egl.cpp` + loaders) e `libMangoHud.so`
  (`src/vulkan.cpp`).
- **Restrições**: Linux; sem Meson, sem subprojetos e sem dependências de
  overlay; build em 32 e 64 bits; as duas camadas nunca ficam ativas ao mesmo
  tempo; o daemon não ganha dependência Python nova (apenas stdlib).

## Goals / Non-Goals

**Goals:**

- Camada nativa que faz **só** captura: um evento por quadro apresentado, sem
  overlay, sem HUD e sem cálculo de métrica.
- Cálculo de frametime, FPS e 1% low inteiramente no daemon, em um provedor
  reutilizável por qualquer produtor que emita `{pid, seq, t_ns}`.
- Coexistência de arquivos e de ativação com `vulkan_layer/`, sem colisão.
- Build reprodutível em 64 e 32 bits com `make`, sem toolchain extra além de
  headers GLX/EGL/X11 e Vulkan.

**Non-Goals:**

- Reescrever, alterar ou remover `vulkan_layer/` e o provedor `vulkan_frame`.
- Suportar Frame Generation (sem hook de acquire, sem separação app/saída).
- Deduplicar múltiplos hooks disparados no mesmo quadro: um datagrama por
  chamada de troca/present, como no MangoHud.
- Persistir histórico além da janela de `window_ms` ou agregar múltiplos
  processos em uma única amostra.
- Empacotar como extensão Flathub ou instalar em nível de sistema.

## Decisions

### D1 — Três bibliotecas por arquitetura, espelhando o stable

`daemon-frame-capture/` produz, por arquitetura (64 e 32 bits):

| Artefato | Origem no stable | Papel |
| --- | --- | --- |
| `libmontrics_capture_shim.so` | `src/gl/shim.c`, `src/real_dlsym.c`, `src/elfhacks.c`, `include/elfhacks.h` | pré-carregado; interpose `dlsym`/`dlerror`, faz forwarding e carrega a lib adjacente |
| `libmontrics_capture_gl.so` | `src/gl/inject_glx.cpp`, `src/gl/inject_egl.cpp`, `src/loaders/loader_glx.*`, `src/loaders/loader_x11.*` | hooks de troca e resolvedores `GetProcAddress` |
| `libmontrics_capture_vk.so` + manifestos | `src/vulkan.cpp` (plumbing), `src/mangohud.json.in` | layer implícita Vulkan com hook de present |

**Alternativa rejeitada:** uma única biblioteca GL sem shim. Sem o interposer de
`dlsym`, aplicações que resolvem `glXSwapBuffers`/`eglSwapBuffers` por `dlsym` ou
`GetProcAddress` escapam da captura — exatamente a cobertura que o shim do
stable entrega. O shim novo interpõe `dlsym`, ao contrário do shim antigo (que
tem essa proibição em `opengl-telemetry-shim`); são capabilities distintas e as
duas camadas nunca ficam ativas juntas.

### D2 — Build por `Makefile`, sem Meson

`daemon-frame-capture/Makefile` espelha `vulkan_layer/Makefile`: `gcc`/`g++` com
`-fPIC -shared -O2`, alvos de 64 bits e de 32 bits (`-m32 -nostartfiles
-L/usr/lib/i386-linux-gnu`). **Alternativa rejeitada:** build Meson do upstream,
que arrastaria subprojetos (Vulkan-Utility-Libraries, imgui, implot, spdlog),
`glslang` e dependências 32 bits que a spike mediu como caras. Consequência
direta: a redução **precisa** eliminar toda dependência de spdlog, ImGui,
`overlay`, `config`, `blacklist`, `fps_limiter`, `hud_elements`, `control`,
`keybinds`, stats de hardware, dbus e wayland.

### D3 — Emissão no próprio hook, sem buffer e sem thread

O ponto de emissão substitui `do_imgui_swap` / `imgui_render` /
`update_hud_info_with_frametime` por uma função única
`montrics_capture_emit()`: `clock_gettime(CLOCK_MONOTONIC)` e `send()` em um
socket UDP já conectado, com buffer de pilha fixo — sem `malloc`, sem lock, sem
fila e sem arquivo no caminho de apresentação. **Alternativa rejeitada:** buffer
em memória com thread de envio, que adiciona latência, ordenação e código sem
ganho mensurável em loopback.

### D4 — Datagrama JSON de inteiros

Corpo de uma linha: `{"pid":1234,"seq":42,"t_ns":123456789}`. `pid` vem de
`getpid()` cacheado, `seq` de um contador atômico por processo (`uint64_t`,
incrementado a cada quadro), `t_ns` de `CLOCK_MONOTONIC` em nanossegundos.
Como só há inteiros, o problema de separador decimal por `LC_NUMERIC` que a
camada antiga resolve com formatação manual deixa de existir.
**Alternativas rejeitadas:** payload binário empacotado (perde depuração com
captura UDP e não traz ganho mensurável em loopback) e inclusão de `api`/`kind`
(contraria a agnosticidade exigida).

### D5 — Âncora temporal na própria stream

As janelas do provedor usam como `now` o **último `t_ns` recebido do `pid`
selecionado**, não o relógio do daemon: `t_ns` vem do `CLOCK_MONOTONIC` do
processo emissor e a base pode divergir entre processos ou sandboxes. A
vivacidade (stale) usa o relógio local de chegada dos datagramas.
**Alternativa rejeitada:** comparar com `time.clock_gettime(CLOCK_MONOTONIC)` do
daemon, que acopla o provedor à base de relógio do emissor.

### D6 — Cálculo das métricas

- Frametime: `t_ns[i] - t_ns[i-1]` do mesmo `pid`, aceito somente quando
  `seq == seq_anterior + 1` e `0 < delta <= 250 ms`. Delta descartado (seq
  pulado, delta acima de 250 ms, delta zero/negativo) **reinicia a linha de
  base** no quadro corrente e não vira amostra.
- Diferença para a camada antiga: o gap **não** descarta a janela. Em uma janela
  de 10 s, descartar a janela inteira a cada alt-tab tornaria o 1% low
  inútil; descartar apenas o delta mantém as amostras anteriores.
- 1% low (`fps_out_min`): amostras com `t_ns` em `[now - window_ms, now]`,
  ordenadas de forma decrescente; `idx = floor(0.01 * N) - 1`;
  `fps_out_min = int(1000 / sorted[idx])`, com `sorted[idx]` em milissegundos. É
  a fórmula consolidada do MangoHud stable (`fpsMetrics::calculate`), e **não**
  a média dos `k = max(1, floor(0.01 * N))` piores frametimes da camada antiga.
  Com `N < 100` o índice é inválido e o MangoHud não calcula o 1% low: o
  provedor publica `fps_out_min = 0`, sem sentinela `-1`; janela sem amostras,
  idem `0`.
- FPS corrente (`fps_out`): `int(1000 * N / soma_ms + 0.5)` sobre as amostras da
  janela de `fps_window_ms`; `ft_out` é o último frametime válido da janela, com
  duas casas.
- Publicação: `fps_app = fps_out`, `fps_app_min = fps_out_min`,
  `ft_app = ft_out`, `fg_active = False`.

### D7 — Estado por `pid` com memória limitada

`dict[pid] -> estado` com `last_seq`, `last_t_ns` e uma `deque` de
`(t_ns, ft_ms)` aparada na janela de `window_ms`. Um `pid` sem datagramas há
mais de `window_ms` é descartado. Volume típico: 240 fps × 10 s = 2400 amostras
por processo. **Alternativa rejeitada:** estado único global, que corromperia o
cálculo com dois processos emissores.

### D8 — Leitura: espera limitada + drain não-bloqueante

`receive_telemetry()` faz `select` com espera limitada (padrão 0,5 s) e, depois
do primeiro datagrama, consome todos os disponíveis sem bloquear. A espera
limitada é obrigatória: `ComponentMonitor.listening` usa `acquire_pause = 0.0`,
então um `read()` puramente não-bloqueante colocaria a thread do monitor em
laço ocupado. A publicação é limitada a `sample_interval_ms` (padrão 500), para
não recalcular as janelas a cada datagrama. **Alternativa rejeitada:** trocar
para `ComponentMonitor.polling`, que mudaria a semântica de `idle_timeout` e de
`WARNING` já especificadas.

### D9 — Cadência versus expiração

Com publicação a cada `<= 500 ms` enquanto há quadros e `idle_timeout = 2.0 s`,
o monitor nunca expira com o jogo rodando e expira cerca de 2 s depois de o jogo
parar — sem `WARNING`, como exige a política de fonte de eventos.

### D10 — Nomes, ativação e diretórios próprios

Variáveis próprias: `MONTRICS_CAPTURE_ENABLE` / `MONTRICS_CAPTURE_DISABLE`
(layer Vulkan, via `enable_environment`/`disable_environment` do manifesto),
`MONTRICS_CAPTURE_GL_ENABLE` / `MONTRICS_CAPTURE_GL_DISABLE` (shim GL) e
`MONTRICS_CAPTURE_PORT`. Manifesto `VK_LAYER_MONTRICS_capture` com `functions`
apontando `vkNegotiateLoaderLayerInterfaceVersion`. Diretórios próprios
(`~/.local/share/vulkan/implicit_layer.d/montrics_capture*.json`,
`~/.local/lib/montrics-capture/...`), sem tocar nos caminhos de `vulkan_layer/`.
Isso torna impossível ativar as duas camadas por engano e impossível uma
instalação sobrescrever a outra.

### D11 — Configuração e validação de faixa no builder

`frame_udp` entra em `SUPPORTED_MONITOR_TYPES`; os parâmetros `port`, `pid`,
`window_ms`, `fps_window_ms` e `sample_interval_ms` são opcionais e repassados
ao builder. A validação de faixa fica **no builder** (`ERROR` + provedor nulo
`TelemetryProvider(FrameTelemetry)`), e não em `validate_monitors_map`: hoje a
validação de config só checa id e tipo, e um tipo inválido já derruba o
carregamento — mexer nisso mudaria a semântica de falha da configuração sem
necessidade. `default_monitors()` continua declarando `frame` como
`vulkan_frame`.

### D12 — Tabela de dispatch mínima em vez de vendorizar o subprojeto

A camada Vulkan usa uma struct de dispatch própria, com apenas os `PFN` que a
camada encadeia (create/destroy de instance e device, `Get*ProcAddr`,
swapchain e `vkQueuePresentKHR`), carregados por `fpGetDeviceProcAddr` — como já
faz `vulkan_layer/vk_montrics_layer.c`. **Alternativa rejeitada:** vendorizar
`Vulkan-Utility-Libraries` (é um subprojeto inteiro para uma dúzia de
ponteiros).

### D13 — Testes: agregação pura separada do socket

A lógica de janelas/1% low fica em uma função/módulo puro que recebe uma
sequência de datagramas e devolve `FrameTelemetry`, testável sem socket nem
tempo real; o provedor com socket é testado em loopback, em porta efêmera. A
camada C não tem teste unitário: é verificada por build, por `file` nos
artefatos e por captura de datagramas em jogo (aceite manual).

### D14 — `glad` na redução GL: decidido pelo código do stable

O `inject_glx.cpp` do stable inclui `<glad/glad.h>` (linha 21) mas **não usa
nenhum símbolo `glad_*`**: os únicos usos de API GL (`GL_BUFFER_SIZE`,
`GL_VIEWPORT`, `GL_SCISSOR_BOX`, `glGetIntegerv`) estão dentro de
`do_imgui_swap`/`imgui_create`, que a redução substitui por
`montrics_capture_emit()`. `loader_glx.h` inclui apenas `gl/gl.h` e `<dlfcn.h>`
(resolvedores por `decltype(&::glX…)`), `loader_x11.h` inclui `X11/Xlib.h` e
`<dlfcn.h>`, e `inject_egl.cpp` não inclui `glad`. Conclusão: a redução **não
precisa** de `glad`. Se, mesmo assim, um resolver `GetProcAddress` da redução
exigir declarações GL, copia-se a parte mínima de `glad` para
`daemon-frame-capture/src/glad/` com atribuição em
`daemon-frame-capture/THIRD_PARTY_LICENSES.md` — `glad` não é descartado por
princípio, e sim porque o código reduzido não o usa. **Alternativa rejeitada:**
vendorizar `glad` inteiro preventivamente, somando milhares de linhas sem uso.

### D15 — Dependências do build 32 bits: obter, não apenas registrar

Com a autorização do usuário para adicionar libs, a task de build 32 bits passa
a **obter** as dependências i386 em vez de só registrar bloqueio: instalar no
host os pacotes que a compilação `-m32` exigir (`glibc-devel.i686`,
`libstdc++-devel.i686` e o que o probe acusar) ou, se o host não permitir, rodar
o mesmo alvo dentro de `flatpak run --devel org.freedesktop.Sdk//25.08`, que já
tem `org.freedesktop.Sdk.Compat.i386//25.08` instalado. `BUILD32.md` registra o
que foi instalado ou usado; `status: bloqueado` fica restrito ao caso em que os
dois caminhos falham. **Alternativa rejeitada:** manter o 32 bits como
"bloqueado" por padrão, o que deixaria a cobertura de 32 bits sem medição.

## Risks / Trade-offs

- **Redução do código copiado quebra a compilação por includes encadeados** →
  reduzir em ordem (cortar `gl_hud`/`overlay`/`config` primeiro, compilar,
  repetir), registrar a proveniência e o diff em `daemon-frame-capture/README.md`;
  se um header do MangoHud for inevitável, copiar só o header necessário; se uma
  lib pequena do stable (por exemplo `glad`) for inevitável, copiar a parte
  mínima com atribuição em `daemon-frame-capture/THIRD_PARTY_LICENSES.md`.
- **Interposição de `dlsym` pode quebrar aplicações** (o shim antigo a proíbe) →
  variáveis de ativação próprias com escape hatch, nunca ativar junto com a
  camada antiga, e validar em jogo (TowerFall/Overcooked/Plague Inc).
- **Duas camadas ativas na mesma porta misturam payloads** → variáveis de
  ativação distintas, `MONTRICS_CAPTURE_PORT` e o provedor ignorando payloads
  fora do contrato; documentar que dois monitores simultâneos exigem portas
  distintas.
- **Perda de datagramas em loopback sob carga** → `seq` detecta a perda e o
  delta correspondente é descartado; perde-se a amostra, não o valor.
- **Base de relógio divergente entre processos** → âncora na própria stream (D5).
- **1% low diverge numericamente da camada antiga** (janela de 10 s contra 1 s e
  percentil por índice contra média dos maiores 1%) → esperado; a comparação no
  aceite precisa explicitar método e janela de cada lado.
- **Janela com menos de 100 amostras não produz 1% low** (`fps_out_min = 0`,
  como no MangoHud) → em taxa baixa ou logo após iniciar o stream o campo fica
  em `0`; zera em vez de inventar sentinela.
- **Build 32 bits depende de toolchain e headers i386** → a task de build obtém
  as dependências (pacotes i386 no host, autorizados pelo usuário, ou SDK 25.08
  com `Sdk.Compat.i386//25.08`) e registra o que usou; `status: bloqueado` só
  resta se os dois caminhos falharem.
- **`glXSwapBuffersMscOML` e `glXSwapBuffers` chamados em sequência** → um
  datagrama por chamada, sem dedupe (mesmo comportamento do MangoHud).
- **Volume de datagramas (~240/s por processo)** → drain em lote e cadência de
  publicação; custo medido em teste.

## Migration Plan

- Nada muda por padrão: `vulkan_frame` continua default e `vulkan_layer/` fica
  intacto.
- Para usar a nova camada: compilar e instalar `daemon-frame-capture/`, ativar
  com as variáveis próprias e declarar
  `frame: {type: frame_udp, port: 9881}` em `~/.config/Montrics/config.yml`.
  Para comparar com a camada antiga, usar portas distintas nos dois monitores.
- Rollback: remover manifesto e artefatos da camada nova e voltar o monitor
  para `vulkan_frame`; não há estado persistido a migrar.

