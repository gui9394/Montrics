# Spike: client MangoHud via UDP — relatório final

Change: `mangohud-udp-client-spike`. Scratch fora do repositório:
`/var/home/paulo/montrics-spike/`. Este relatório é o único entregável desta
change no repositório. Todas as afirmações numéricas citam o arquivo de
captura de origem em `captures/` (caminhos completos na seção Evidências).

**Caminho A** = `mangohud-next` (branch `next-merge`, pin
`37a43d05fcee0eac61ccd7059bf4887c0217cf0e`, HEAD de 2026-06-05 —
`captures/upstream-next.md`) com sink de frames crus + agregador externo
descartável. **Caminho B** = MangoHud stable v0.8.4
(`captures/upstream-stable.md`) com emissor do payload canônico de sete
chaves reaproveitando o `frametime_ms` já calculado.

> **Lacuna aceita pelo usuário — não é sucesso.** O Caminho A emitiu
> **0 pacotes** no TowerFall/OpenGL (`captures/pathA-gl.jsonl` e
> `captures/pathA-gl-canonical.jsonl` com 0 linhas — `captures/payload-comparison.md`).
> O usuário aceitou essa lacuna para encerrar a spike; ela permanece uma
> limitação explícita, pesa na recomendação abaixo e não foi corrigida.

## Resumo executivo

- Os dois caminhos foram medidos nos mesmos jogos e no mesmo processo que a
  camada/shim atuais (TowerFall 251470/OpenGL e CS2 730/Vulkan, portas
  separadas) — `captures/payload-comparison.md`.
- **Cobertura medida:** o Caminho B emitiu nas duas APIs — 45 pacotes em GL
  (`captures/pathB-gl.jsonl`) e 46 em Vulkan (`captures/pathB-vk.jsonl`);
  o Caminho A emitiu 46 pacotes canônicos em Vulkan
  (`captures/pathA-vk-canonical.jsonl`, a partir de 6031 frames crus em
  `captures/pathA-vk.jsonl`) e **0 em GL** (`captures/pathA-gl.jsonl`,
  `captures/pathA-gl-canonical.jsonl` — `captures/payload-comparison.md`).
- **Daemon:** os 91 pacotes do Caminho B (45 GL + 46 VK) foram aceitos por
  `VulkanFrameProvider.parse_packet` sem nenhuma mudança no daemon
  (`captures/pathB-daemon.md`). O Caminho A, por desenho, exige o agregador
  fora do client (`tools/raw_aggregator.py` no scratch — `captures/patch-next.md`),
  o que em produção seria código novo a manter (dentro ou fora do daemon).
- **Qualidade do 1% low:** em Vulkan, o A reproduz a camada quase exatamente
  (MAE 0,02 em `fps_out_min` — `captures/low1pct-comparison.md`); o B diverge
  por fase de janela, não por método (MAE 1,67 em VK e 4,22 em GL por
  timestamp, mediana 0 nas duas APIs — `captures/low1pct-comparison.md`).
- **Frame Generation:** sem título com FG real para a GPU do ambiente
  (`captures/fg-evaluation.md`); na fixture sintética, a janela 2 teve
  `fg_active=true` (`captures/fg-synthetic.canonical.jsonl`). O A separa
  app/out depois do patch (hooks de acquire com timestamp —
  `captures/patch-next.md`); o stable não tem hook de acquire
  (`captures/patch-stable.md`), portanto o B é estruturalmente cego a FG.

## Recomendação

**Adotar o Caminho B (MangoHud stable v0.8.4) como base do client de
produção**, com as ressalvas da seção "Riscos e o que falta para produção".
Justificativa, nos três eixos pedidos:

1. **Cobertura (decisivo).** O B entregou pacotes nas duas APIs nos jogos de
   teste (45 em GL, 46 em VK — `captures/pathB-gl.jsonl`,
   `captures/pathB-vk.jsonl`). O A entregou só em Vulkan e **zero em GL**
   (0 linhas em `captures/pathA-gl.jsonl` e `captures/pathA-gl-canonical.jsonl`
   — `captures/payload-comparison.md`). Uma base de produção que não cobre
   GL hoje — e cuja causa não foi isolada nesta spike — não pode ser a
   recomendação, mesmo com a lacuna aceita pelo usuário. Extrapolar o
   resultado VK do A para GL seria inventar evidência.
2. **Esforço.** O patch do B é mínimo e localizado: +133/−0 em 1 arquivo
   (`captures/patch-stable.md`, `captures/cost-metrics.json`), sem nova
   dependência e **sem vendor de nada**. O A exigiu +113/−2 em 3 arquivos
   (`captures/patch-next.md`), mais o sink contornando todo o IPC/D-Bus com o
   server (`captures/next-no-server.md`, `captures/patch-next.md`), mais um
   agregador externo que em produção vira componente mantido. No build, o
   next ainda precisou de **yaml-cpp vendorizado** porque, mesmo com
   `-Dwith_server=false`, o `ipc` inclui `server/config.h` →
   `<yaml-cpp/yaml.h>` (`captures/build-next.md`); o stable não precisa
   (`captures/build-stable.md`, `captures/cost-metrics.json`).
3. **Maturidade do upstream.** O B parte da tag estável v0.8.4, commit de
   2026-05-27 (`captures/upstream-stable.md`); o A parte de um branch WIP
   (`next-merge`) cujo HEAD pinado é de 2026-06-05 e que acumula 0 commits
   desde o pin (`captures/upstream-next.md`) — ou seja, nem estável nem
   andando. O churn alto do stable (347 commits em `master` desde a tag —
   `captures/upstream-stable.md`) é custo de manutenção real, mas sobre uma
   base lançada e conhecida; o risco do `next-merge` é o ramo parar ou mudar
   de rumo sem release (ver Riscos).

**O que o B entrega de pior, honestamente:** (i) divergência de 1% low por
fase de janela maior que a do A em VK (MAE 1,67 VK / 4,22 GL contra 0,02 do A
— `captures/low1pct-comparison.md`), embora com o mesmo método e mediana 0;
(ii) cegueira estrutural a Frame Generation e a `fps_app` real, por falta de
hook de acquire (`captures/patch-stable.md`) — corrigir isso é trabalho de
produção não incluído nos +133 linhas atuais; (iii) viés de +1 frame/janela
na contagem (`captures/low1pct-comparison.md`, via
`captures/patch-stable.md`).

**Condição de revisão:** se a separação app/out e a detecção de FG virarem
requisito duro de produto, e se o sink GL do A for feito funcionar e medido,
a recomendação deve ser reavaliada — nesse eixo o A é hoje superior
(`captures/pathA-vk-canonical.jsonl` separa os sinais;
`captures/fg-synthetic.canonical.jsonl` tem `fg_active=true` na janela 2).
Esta spike **não** mediu FG real em nenhum dos dois caminhos.

## Tabela comparativa — Caminho A vs Caminho B

| Eixo | Caminho A — mangohud-next | Caminho B — stable v0.8.4 |
|---|---|---|
| Arquitetura | Sink de frames crus (`{"kind","t_ns"}` por evento) + agregador externo que reproduz as regras da camada (`captures/patch-next.md`) | Emissor do payload canônico de 7 chaves na janela, no próprio client (`captures/patch-stable.md`) |
| Hook points VK | `QueuePresentKHR`, `AcquireNextImageKHR`, `AcquireNextImage2KHR` em `layer.cpp` (`captures/patch-next.md`) | Ponto único em `update_hud_info_with_frametime` (`src/overlay.cpp`), alimentado por `overlay_QueuePresentKHR` (`src/vulkan.cpp`) (`captures/patch-stable.md`) |
| Hook points GL | `mangohud()` em `gl_hooks.cpp`, chamado pelos 5 wrappers de swap (`captures/patch-next.md`) | Mesmo ponto único, via `eglSwapBuffers`, `glXSwapBuffers`/`glXSwapBuffersMscOML` → `imgui_render` → `update_hud_info` (`captures/patch-stable.md`) |
| Hook de acquire | Sim, depois do patch, com `t_ns` (`captures/patch-next.md`); upstream só usava acquire para o fps limiter, sem timestamp (`captures/fg-evaluation.md`) | **Não há** em `src/vulkan.cpp` nem no patch (`captures/patch-stable.md`) → `fps_app = fps_out`, `fg_active` sempre `false` |
| Patch | **+113/−2 em 3 arquivos** (`gl_hooks.cpp`, `layer.cpp`, `spike_sink.h` novo) (`captures/patch-next.md`, `captures/cost-metrics.json`) | **+133/−0 em 1 arquivo** (`src/overlay.cpp`) (`captures/patch-stable.md`, `captures/cost-metrics.json`) |
| Dependências | Precisa de **yaml-cpp vendorizado** (0.8.0): com `-Dwith_server=false` o meson nem procura a dependência, mas o `ipc` inclui `server/config.h` (`captures/build-next.md`) | **Não** precisa de yaml-cpp nem de vendor; deps resolvidas no SDK 26.08 (`captures/build-stable.md`) |
| Build 64 bits | 37 s de ninja / 39 s total **aquecido** (135/135, ccache e subprojetos já baixados) (`captures/build-next.md`) | 134 s de ninja frio (+13 s de setup, 147 s total, 111/111) (`captures/build-stable.md`) |
| Tamanho das libs | `libMangoHud-next.so` 11.998.928 bytes (base) / 12.003.440 bytes (patchado, +4.512) (`captures/build-next.md`, `captures/patch-next.md`) | `libMangoHud.so` 17.853.224 / patchada 17.857.680 bytes (+4.456); `libMangoHud_opengl.so` 17.370.616 / 17.375.080 bytes (`captures/build-stable.md`, `captures/patch-stable.md`, `captures/cost-metrics.json`) |
| Upstream / churn | Branch `next-merge` WIP; HEAD pinado 2026-06-05; **0 commits desde o pin** (`captures/upstream-next.md`) | Tag v0.8.4 (2026-05-27); **347 commits** em `master` desde a tag (`captures/upstream-stable.md`) |
| Sem server / IPC | Sem server o client não entrega nada: handshake `on_connect`, config, `request_fd`/`frame_ready` e `frame_samples` ausentes; erro de bus a cada ~1 s (`captures/next-no-server.md`). O patch contorna IPC, fps limiter e overlay no modo spike (`captures/patch-next.md`) | Autossuficiente: sem server por desenho; o emissor não conversa com daemon nenhum (`captures/patch-stable.md`) |
| Cobertura medida | VK: sim (46 canônicos). **GL: 0 pacotes** (`captures/pathA-gl.jsonl`, `captures/pathA-gl-canonical.jsonl`) | GL: sim (45). VK: sim (46) (`captures/pathB-gl.jsonl`, `captures/pathB-vk.jsonl`) |
| Daemon | Exige agregador novo em produção (protótipo no scratch) (`captures/patch-next.md`) | **Intocado**: 91/91 pacotes parseados (`captures/pathB-daemon.md`) |
| 1% low | Método idêntico ao da camada; VK: 45/46 janelas exatas em `fps_out_min` vs camada (`captures/low1pct-comparison.md`) | Janela própria ≥1 s, descarte >250 ms, média dos maiores 1% — **não** o `fpsMetrics` de 10k (`captures/patch-stable.md`); divergência por fase (ver seção 1% low) |
| Frame Generation | Separa app/out depois do patch; agregador detecta na fixture sintética (`captures/fg-evaluation.md`, `captures/fg-synthetic.canonical.jsonl`) | Não separa; `fg_active=false` sempre (`captures/patch-stable.md`) |
| 32 bits | Alto/bloqueado: `Sdk.Compat.i386//26.08` não instalado (`captures/arch-32bit.md`) | Viável em princípio: `Sdk.Compat.i386//25.08` instalado; custo moderado de deps/config (`captures/arch-32bit.md`) |

Tempos de build do patchado do stable não foram registrados na fonte
(null em `captures/cost-metrics.json`); não inventamos um número.

## Medições por jogo (payload e valores)

Método: janelas de 1 s alinhadas por índice ordinal na mesma execução
(validação temporal quando há `t_mono_ns`); baseline é de execuções
próprias e serve como distribuição, não como par estrito
(`captures/payload-comparison.md`).

### Cobertura (houve pacote?)

| Fonte | GL — TowerFall | VK — CS2 |
|---|---|---|
| Baseline (camada/shim atual) | sim — 59 em `captures/baseline-gl.jsonl` | sim — 51 em `captures/baseline-vk.jsonl` |
| Caminho A canônico | **não — 0 em `captures/pathA-gl.jsonl` e `captures/pathA-gl-canonical.jsonl`** (`captures/payload-comparison.md`) | sim — 46 em `captures/pathA-vk-canonical.jsonl` (de 6031 crus em `captures/pathA-vk.jsonl`) |
| Camada simultânea à execução A | sim — 56 em `captures/pathA-gl-layer.jsonl` | sim — 46 em `captures/pathA-vk-layer.jsonl` |
| Caminho B | sim — 45 em `captures/pathB-gl.jsonl` | sim — 46 em `captures/pathB-vk.jsonl` |
| Camada simultânea à execução B | sim — 46 em `captures/pathB-gl-layer.jsonl` | sim — 46 em `captures/pathB-vk-layer.jsonl` |

Único caso sem emissão: o Caminho A em GL (0 pacotes contra 56 da camada
simultânea — `captures/payload-comparison.md`). Todas as demais fontes
emitiram nas duas APIs.

### Valores por fonte (médias, todos os pacotes de cada arquivo)

De `captures/payload-comparison.md` (média ± desvio amostral):

- GL: `captures/baseline-gl.jsonl` (n=59) `fps_out` 165,53 ± 37,89;
  `captures/pathB-gl.jsonl` (n=45) 162,96 ± 42,51;
  `captures/pathB-gl-layer.jsonl` (n=46) 161,85 ± 43,04.
  As médias GL misturam menu (~60 fps) e gameplay (~180 fps), por isso os
  desvios são grandes e as fontes não são diretamente comparáveis
  (`captures/payload-comparison.md`).
- VK: `captures/baseline-vk.jsonl` (n=51) `fps_out` 63,51 ± 2,18;
  `captures/pathA-vk-canonical.jsonl` (n=46) 63,43 ± 2,71 (com
  `fps_app` 63,50 ± 2,37 — separado);
  `captures/pathB-vk.jsonl` (n=46) 64,57 ± 2,80;
  `captures/pathB-vk-layer.jsonl` (n=46) 63,52 ± 2,71
  (`captures/payload-comparison.md`).
- Em todas as fontes exceto o canônico A em VK, `fps_app == fps_out` em
  100% dos pacotes (sem sinal de app separado). No canônico A em VK,
  `fps_app_min != fps_out_min` em 24/46 pacotes e `ft_app != ft_out` em
  44/46 (`captures/payload-comparison.md`, sobre
  `captures/pathA-vk-canonical.jsonl`).
- `fg_active=false` em 100% dos pacotes de todos os arquivos comparados
  (0 `true` — `captures/payload-comparison.md`).

### Pareados na mesma execução (comparação estrita)

De `captures/payload-comparison.md`:

- **A canônico − camada, CS2/VK** (n=46): `fps_out` média|diff| 0,04,
  maior 1; `fps_out_min` média|diff| 0,02, maior 1 (`captures/pathA-vk-canonical.jsonl`
  × `captures/pathA-vk-layer.jsonl`).
- **B − camada, TowerFall/GL** (n=45): `fps_out` média|diff| 1,51, maior 22
  (transição menu→gameplay, índice 6); `fps_out_min` média|diff| 4,22,
  maior 34 (`captures/pathB-gl.jsonl` × `captures/pathB-gl-layer.jsonl`).
- **B − camada, CS2/VK** (n=46): `fps_out` média|diff| 1,04, maior 4
  (viés de +1 frame/janela); `fps_out_min` média|diff| 0,98 por índice,
  maior 17 (`captures/pathB-vk.jsonl` × `captures/pathB-vk-layer.jsonl`).

`ft_out` é a amostra instantânea do fim da janela e é ruidoso por
construção: maior |diff| de 0,97 ms em GL e 8,49 ms em VK para B × camada,
contra 0,02 ms para A canônico × camada em VK
(`captures/payload-comparison.md`).

### Daemon (Caminho B)

91/91 pacotes do B (45 GL + 46 VK) viraram `FrameTelemetry` via o parser
atual, 0 erros (`captures/pathB-daemon.md`, sobre
`captures/pathB-gl.jsonl` e `captures/pathB-vk.jsonl`). O daemon não precisa
mudar para o Caminho B.

## 1% low

**Esclarecimento de método (corrige a descrição inicial da task 5.2).**
O emissor do B **não** usa o `fpsMetrics` upstream (buffer rolante de
10 000 frametimes, percentil por índice, thread assíncrona): ele mantém
janela própria ≥1 s, descarta a janela quando um intervalo passa de
250 ms e calcula o 1% low pela média dos maiores 1% dos frametimes da
janela (`k = max(1, (int)(count × 0.01))`), consumindo o mesmo
`frametime_ms` vizinho ao `fpsmetrics->update(...)` sem ler
`copy_metrics()` (`captures/patch-stable.md`). Ou seja: **o B patchado usa
a mesma janela de 1 s e o mesmo método da camada atual**, não o
`fpsMetrics` de 10k. A divergência do B é de fase de janela, não de
método (`captures/low1pct-comparison.md`).

Medições (`captures/low1pct-comparison.md`):

- **A vs camada (VK):** MAE **0,02** em `fps_out_min`; 45/46 janelas exatas
  (`captures/pathA-vk-canonical.jsonl` × `captures/pathA-vk-layer.jsonl`).
  Em `fps_app_min` o MAE é 0,87 — mas aí a divergência é de sinal (o A mede
  acquire real; a camada publicou fallback app = saída), não de cálculo.
- **B vs camada:** MAE **1,67 em VK** (alinhamento por timestamp, 45 pares;
  0,98 por índice, 46 pares) e **4,22 em GL** (45 pares), com **mediana 0
  nas duas APIs** (`captures/pathB-vk.jsonl` × `captures/pathB-vk-layer.jsonl`;
  `captures/pathB-gl.jsonl` × `captures/pathB-gl-layer.jsonl`). Os outliers
  são hitches de borda atribuídos a janelas vizinhas pela deriva de fase
  (até 700,8 ms de deslocamento entre janelas pareadas em VK por índice —
  `captures/low1pct-comparison.md`), amplificados pelo fato de que, abaixo
  de 200 frames/janela, `k = 1` e o "1% low" de 1 s é, na prática, o inverso
  do pior frametime do segundo (`captures/low1pct-comparison.md`, sobre
  `captures/pathA-vk.jsonl`).
- Gaps >250 ms descartam a janela nos três caminhos: em
  `captures/pathA-vk.jsonl` há 2 gaps (5605,7 ms e 755,2 ms) e nenhuma
  janela emitida os contém (`captures/low1pct-comparison.md`).

O contrafactual "e se o B usasse o percentil de 10k" está analisado (sem
medição do B real) em `captures/low1pct-comparison.md`: janela efetiva
crescente até ~10 000 frames, sem descarte de 250 ms e com defasagem de
thread — pioraria a semântica canônica. Não recomendamos esse caminho.

## HUD desativado (`no_display`)

Gate encontrado no stable: `update_hud_info` só chama
`update_hud_info_with_frametime` quando `!no_display || logger->is_active()`
(`src/overlay.cpp:450`). O emissor da spike estava dentro dessa função, então
`no_display=1` sem logging produziria 0 pacotes.

Correção aplicada no patch da spike: a chamada `MontricsSpikeOnFrame` passou
para `update_hud_info`, antes do gate, e o ramo `else` avança
`sw_stats.last_present_time` para o próximo frametime não virar gap. O patch
regenerado tem +137/−0 em `src/overlay.cpp` (antes do ajuste, +133/−0).

Validação com `MANGOHUD_CONFIG=no_display` (HUD oculto: `render_imgui` só
desenha dentro de `!no_display`, `src/overlay.cpp:834`; VK retorna em
`src/vulkan.cpp:505`/`838`):

| Jogo | API | Pacotes | Válidos | Amostra |
|---|---|---|---|---|
| TowerFall | GL | 21 | 21 | 61 FPS, ft 16,92 ms (`captures/nohud-gl.jsonl`) |
| CS2 | VK | 71 | 71 | 50 FPS, ft 24,20 ms (`captures/nohud-vk.jsonl`) |

O manifesto do layer precisa de
`"functions": {"vkNegotiateLoaderLayerInterfaceVersion":
"vkNegotiateLoaderLayerInterfaceVersion"}`; o valor
`vkNegotiateLayerInterfaceVersion` (presente no template
`src/mangohud.json.in`) faz o loader não carregar o layer em VK — foi o que
produziu 0 pacotes no primeiro teste do CS2.

## Frame Generation

- **Sem título com FG real** para a GPU do ambiente (RX 6600 XT): nenhum
  título instalado expõe FG nessa combinação; CS2 não tem opção de FG
  (`captures/fg-evaluation.md`). Logo, FG real **não foi medido em nenhum
  caminho** — tudo abaixo é fixture sintética e leitura de código.
- **Fixture sintética:** 30 acquires/s e 60 presents/s;
  `captures/fg-synthetic.canonical.jsonl` (2 janelas): janela 1 com
  `fps_app=30`, `fps_out=60`, `fg_active=false`; janela 2 com
  `fps_app=30`, `fps_out=60`, `fg_active=true` (histerese de 2 janelas —
  `captures/fg-evaluation.md`).
- **Caminho A:** o upstream do next só usa acquire para o fps limiter, sem
  timestamp; **só depois do patch** o sink emite `t_ns` por acquire/present
  e o agregador separa app/out (`captures/patch-next.md`,
  `captures/fg-evaluation.md`). Medido sem FG real: em
  `captures/pathA-vk-canonical.jsonl`, `fps_app` e `fps_out` diferem onde o
  sinal existe (`captures/payload-comparison.md`).
- **Caminho B (stable):** não tem acquire (`captures/patch-stable.md`) →
  `fps_app = fps_out` e `fg_active=false` sempre; detectar FG exigiria um
  hook de acquire novo em `src/vulkan.cpp`, **não incluído** nos +133/−0 do
  patch atual (`captures/fg-evaluation.md`).
- Nas capturas reais, `fg_active=false` em 100% dos pacotes de todos os
  arquivos (`captures/payload-comparison.md`): nenhum caminho pode ser
  validado quanto a FG com estes dados.

## As sete perguntas da spike

1. **Pontos de hook e tamanho do patch?** A: `QueuePresentKHR` +
   `AcquireNextImage{KHR,2KHR}` e `mangohud()` (GL), +113/−2 em 3 arquivos
   (`captures/patch-next.md`). B: ponto único em
   `update_hud_info_with_frametime`, +133/−0 em 1 arquivo
   (`captures/patch-stable.md`).
2. **O que quebra no next sem server?** Tudo que depende do server:
   `on_connect`/hash de ABI, config, `request_fd`/`frame_ready` (dmabuf),
   `frame_samples`; o client loga erro de bus a cada ~1 s e não entrega
   métrica nem overlay (`captures/next-no-server.md`). O patch do A contorna
   IPC/IPC-seeding/fps-limiter no modo spike (`captures/patch-next.md`).
3. **Quais dados por quadro cada base expõe?** A (depois do patch): um
   evento cru com timestamp monotônico por present e por acquire, mesma
   base de relógio (`captures/patch-next.md`). B: o `frametime_ms` já
   calculado por present (VK e GL convergem para ele), sem acquire
   (`captures/patch-stable.md`).
4. **Cobertura GL e Vulkan?** B: GL e VK medidos (45 e 46 pacotes —
   `captures/pathB-gl.jsonl`, `captures/pathB-vk.jsonl`). A: VK medido
   (46 canônicos de 6031 crus — `captures/pathA-vk-canonical.jsonl`,
   `captures/pathA-vk.jsonl`); **GL zero** (`captures/pathA-gl.jsonl`).
5. **Qualidade do 1% low?** Mesmo método nos três (janela 1 s, descarte
   >250 ms, média dos maiores 1%) (`captures/low1pct-comparison.md`,
   `captures/patch-stable.md`). A reproduz a camada em VK (MAE 0,02);
   B diverge por fase (MAE 1,67 VK / 4,22 GL, mediana 0)
   (`captures/low1pct-comparison.md`).
6. **Detecção de FG?** Sem FG real (`captures/fg-evaluation.md`). Sintético:
   janela 2 com `fg_active=true` (`captures/fg-synthetic.canonical.jsonl`).
   A separa app/out só depois do patch (`captures/patch-next.md`); B não
   separa e fica cego (`captures/patch-stable.md`).
7. **Esforço de build/instalação (64/32 bits), churn e estabilidade?**
   Build 64: A 37 s aquecido mas com yaml-cpp vendorizado
   (`captures/build-next.md`); B 134 s frio, sem vendor
   (`captures/build-stable.md`). 32 bits: A bloqueado no SDK 26.08, B viável
   no 25.08 (`captures/arch-32bit.md`). Churn: next 0 commits desde o pin de
   2026-06-05 (`captures/upstream-next.md`); stable 347 commits desde
   v0.8.4 de 2026-05-27 (`captures/upstream-stable.md`).

## Riscos e o que falta para produção

Recomendado o B; nada disso está implementado (esta spike não implementa):

- **FG/app no B:** adicionar hook de acquire (`src/vulkan.cpp`) e a lógica
  de `fps_app*`/`fg_active` no emissor — custo adicional não medido, além
  dos +133/−0 atuais (`captures/patch-stable.md`,
  `captures/fg-evaluation.md`). Sem isso, produção B continua cega a FG.
- **Contagem +1 frame/janela do B:** o contador inclui a amostra do
  primeiro frame da janela e desloca `fps_out` em ~1 frame/janela
  (`captures/patch-stable.md`, `captures/low1pct-comparison.md`); corrigir e
  re-medir antes de aposentar a camada atual (hoje a comparação estrita B ×
  camada tem viés de +1,04 em `fps_out` em VK —
  `captures/payload-comparison.md`).
- **Extensão Flatpak:** a spike instalou manifestos nos diretórios de
  usuário do host e do sandbox do Steam (caminho já usado pela camada
  atual), não uma extensão Flatpak de produção; empacotar a extensão (e
  decidir extensão x instalação por usuário) é trabalho novo, fora desta
  spike. Pré-condição do B **validada**: com o emissor fora do gate de
  `no_display`, `MANGOHUD_CONFIG=no_display` emite normalmente (TowerFall
  21 pacotes GL, CS2 71 pacotes VK; `captures/nohud-gl.jsonl`,
  `captures/nohud-vk.jsonl`) e o HUD fica oculto.
- **32 bits:** só Overcooked! 2 (728880) traz executável nativo 32 bits
  (`Overcooked2.x86`) além do 64 bits; TowerFall, Plague Inc e CS2 são
  64 bits puros (`captures/arch-32bit.md`). Para o B, o build i386 depende
  do `Sdk.Compat.i386//25.08` (instalado) mais deps `-dev` 32 bits e
  configuração Meson 32 bits (`captures/arch-32bit.md`); nenhum build
  32 bits foi compilado nesta spike.
- **Manutenção do fork:** o B é um fork patchado da v0.8.4; com 347 commits
  em `master` desde a tag (`captures/upstream-stable.md`), rebase/revisão do
  patch de +133/−0 (`captures/patch-stable.md`) é custo contínuo, inclusive
  para decidir quando sair da tag. O mesmo vale, pior, para o A: manter um
  fork de um branch WIP sem releases.
- **Upstream next WIP:** o `next-merge` está pinado em 2026-06-05 com
  0 commits desde o pin (`captures/upstream-next.md`) — ramo parado pode ser
  descontinuado ou renascer incompatível; e, mesmo pinado, o build sem
  server exige vendorizar yaml-cpp por acoplamento `ipc→render→server`
  (`captures/build-next.md`). É o principal risco de longevidade do A.
- **Lacuna GL do A não resolvida:** 0 pacotes em
  `captures/pathA-gl.jsonl`; se um dia o A for revisitado, diagnosticar por
  que o sink GL não emitiu é o primeiro passo — sem isso, qualquer afirmação
  sobre o A em GL é extrapolação do VK.
- **Evidência volátil:** as capturas vivem no scratch
  (`/var/home/paulo/montrics-spike/`); este relatório transcreve os números.
  Se o scratch for limpo, restam os caminhos abaixo como referência histórica.

## Limitações desta spike

- Sem FG real: a avaliação de FG é fixture sintética + leitura de código
  (`captures/fg-evaluation.md`).
- Baseline de execuções diferentes das dos caminhos A/B: comparações
  baseline × A/B são distribucionais; as estritas são A × camada (VK) e
  B × camada (GL/VK) na mesma execução (`captures/payload-comparison.md`).
- Canônico A sem timestamps: alinhamento por índice, validado pela
  quase-identidade das sequências (maior |diff| de `ft_out` = 0,02 ms)
  (`captures/payload-comparison.md`).
- GL no caminho A vazio (0 pacotes — `captures/pathA-gl.jsonl`,
  `captures/pathA-gl-canonical.jsonl`): nada foi extrapolado de VK para GL.
- Sem overhead de CPU/fps do jogo com precisão estatística (fora de escopo
  por desenho): a spike mede custo de patch/build e valores emitidos.
- Tempos do build patchado do stable não registrados (null —
  `captures/cost-metrics.json`).

## Evidências

Scratch: `/var/home/paulo/montrics-spike/`. Capturas em `captures/`:

- Upstream/build: `captures/upstream-next.md`, `captures/upstream-stable.md`,
  `captures/build-next.md`, `captures/build-stable.md`
- Patches (registros): `captures/patch-next.md`, `captures/patch-stable.md`;
  patches em si: `patches/next-raw-sink.patch` (+113/−2, 3 arquivos),
  `patches/stable-canonical-emitter.patch` (+133/−0, 1 arquivo)
- Sem server / 32 bits: `captures/next-no-server.md`, `captures/arch-32bit.md`
- Baseline: `captures/baseline-gl.jsonl` (59), `captures/baseline-vk.jsonl` (51)
- Caminho A: `captures/pathA-vk.jsonl` (6031 crus),
  `captures/pathA-vk-canonical.jsonl` (46),
  `captures/pathA-vk-layer.jsonl` (46),
  `captures/pathA-gl.jsonl` (0), `captures/pathA-gl-canonical.jsonl` (0),
  `captures/pathA-gl-layer.jsonl` (56)
- Caminho B: `captures/pathB-gl.jsonl` (45), `captures/pathB-vk.jsonl` (46),
  `captures/pathB-gl-layer.jsonl` (46), `captures/pathB-vk-layer.jsonl` (46),
  `captures/pathB-daemon.md` (91/91 parseados)
- Comparações: `captures/payload-comparison.md`,
  `captures/low1pct-comparison.md`, `captures/fg-evaluation.md`,
  `captures/fg-synthetic.canonical.jsonl`
- Custos: `captures/cost-metrics.json` (chaves `next`/`stable`; tempos do
  build patchado do stable como null)
