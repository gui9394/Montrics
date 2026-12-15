# Design

## Context

Ver `proposal.md` - Why para a motivação. O que segue é o estado atual e o que foi verificado no ambiente, que definem o desenho da spike.

**Base atual do Montrics.** `vulkan_layer/vk_montrics_layer.c` é uma implicit layer com hooks em `vkAcquireNextImageKHR`, `vkAcquireNextImage2KHR` e `vkQueuePresentKHR`; fecha janelas de no mínimo 1 s, descarta a janela quando o intervalo entre presents passa de 250 ms, calcula 1% low pela média dos maiores frametimes e emite o payload canônico de sete chaves em `127.0.0.1:9881` (`MONTRICS_LAYER_PORT`). `vulkan_layer/gl_montrics_shim.c` faz o mesmo por `LD_PRELOAD` (GLX, EGL e `SDL_GL_SwapWindow`, sem interpor `dlsym`), ativado por jogo. No daemon, `service/hardware_monitor/frame/vulkan_layer.py` só faz parse do pacote; `ComponentMonitor` expira por `idle_timeout` de 2 s.

**Upstream do next (caminho A).** `mangohud-next/` vive no branch `next-merge` de `flightlessmango/MangoHud` (HEAD `37a43d05fcee`, 2026-06-05, 111 arquivos no subtree). O client está em `mangohud-next/client/`: `layer.cpp` (vkroots, com `QueuePresentKHR`, `AcquireNextImageKHR` e `AcquireNextImage2KHR`), `gl_hooks.cpp` (`eglSwapBuffers`, `eglSwapBuffersWithDamageKHR`, `eglSwapBuffersWithDamageEXT`, `glXSwapBuffers`, `glXSwapBuffersMscOML`) e `vulkan.cpp`/`gl.cpp` para o overlay. O IPC é **sd-bus (D-Bus)**: o client registra matches para `on_connect`, `frame_samples`, `frame_ready`, `spdlog` e `import_failed`; o server tem `on_request_fd`; o client envia `add_to_queue(os_time_get_nano())` no present e `frame_ready(idx, fd)`; as amostras chegam como `a(tt)` = `(seq, t_ns)`, das quais o client deriva frametime (`dt/dseq`), guarda `FT_MAX = 200` frametimes e uma janela de `KEEP_NS = 500 ms`, e conta `n_frames` e `dropped`. Os hooks de acquire só acionam o fps limiter — **não registram timestamp**. A opção meson `with_server` liga `render/` e `server/`.

**Upstream do stable (caminho B).** Tag `v0.8.4`. `src/overlay.cpp` calcula `frametime_ns = now - sw_stats.last_present_time` e chama `update_hud_info_with_frametime()`, que mantém `frametime_data` (200 amostras), `fps = 1000/frametime_ms` e alimenta `fpsmetrics->update()/update_thread()`. `src/fps_metrics.h` implementa `fpsMetrics` com buffer rolante de 10 000 frametimes, cálculo assíncrono em thread própria e percentil por índice (`idx = val * size - 1` sobre os frametimes ordenados de forma decrescente) — não é a média dos maiores 1%. Em `src/vulkan.cpp` há `overlay_QueuePresentKHR` e `ADD_HOOK(QueuePresentKHR)`, e **nenhuma ocorrência de `Acquire`** (sem hook de acquire, logo sem `fps_app` nem FG). GL fica em `src/gl/inject_egl.cpp` e `src/gl/inject_glx.cpp`.

**Ambiente verificado.** Host Fedora 44 sem `meson`, `ninja`, `vkcube`, `glxgears`, `vulkaninfo`, `strace` e `flatpak-builder`. SDK Freedesktop 26.08 tem meson 1.12.1, ninja 1.13.2, gcc 16.2, headers Vulkan 1.4.357, x11/xrandr/xext, wayland-client 1.26, libdrm, `libsystemd` 261 (com `pkg-config systemd` ausente), egl/gl/gbm, glslang, python3, git, rede e `--filesystem=home` funcionando. `org.freedesktop.Sdk.Compat.i386` está instalado apenas em 25.08. Extensão MangoHud 0.8.4 instalada para 25.08 e 26.08. GPU `0000:03:00.0` (vendor `0x1002`, device `0x73ff`). Steam Flatpak com userdata `160064003` e biblioteca `/var/home/paulo/Jogos/Steam`, que contém TowerFall Ascension (251470), Plague Inc: Evolved (246620), Overcooked! 2 (728880), Poly Bridge (367450, bloqueado) e Counter-Strike 2 (730). `localconfig.vdf` já tem launch options do shim GL em vários jogos (`MONTRICS_GL_DEBUG=1 /var/home/paulo/.local/bin/montrics-gl %command%`) e uma entrada `MANGOHUD=1 %command%` — nada disso pode ser perdido. O override do Steam já declara `MONTRICS_LAYER_ENABLE=1`. O `service/.venv` do repositório está quebrado (symlinks para `/usr/bin/python3.12`, que não existe mais; python do sistema é 3.14 sem `pip`).

## Goals / Non-Goals

**Goals:**

- Medir, no mesmo jogo e no mesmo processo, o que cada base consegue emitir por UDP: hook points, dados por quadro, 1% low e FG.
- Quantificar o custo de patch, build e instalação de cada base, e o churn do upstream desde o pin.
- Produzir um relatório com evidência reproduzível e uma recomendação de base.

**Non-Goals:**

- Implementar o client de produção, empacotar extensão Flatpak ou aposentar a camada/shim.
- Alterar `service/`, `firmware/`, `vulkan_layer/` ou `layouts/`, ou commitar qualquer artefato no repositório.
- Usar D-Bus ou o server do next como fonte de métricas.
- Medir overhead de CPU com precisão estatística: a spike registra custo de build/patch e efeitos colaterais observáveis, não um benchmark.

## Decisions

### 1. Scratch fora do repositório e nada commitado

Tudo o que é fonte, build, patch, ferramenta, captura e backup vive em `/var/home/paulo/montrics-spike/`. O único arquivo no repositório é `openspec/changes/mangohud-udp-client-spike/report.md`. A task final confere `git status` limpo fora da change.

- **Por quê:** evita `.so`, patches e capturas no working tree e elimina o risco de commit acidental.
- **Alternativa descartada:** branch ou pasta `spikes/` no repositório — o repositório não tem convenção para isso e o material é descartável.

### 2. Time-box com stop rule

A spike tem duas sessões. Se um caminho não compilar ou não for instrumentável dentro da sessão, ele é registrado como `status: nao-avaliavel` com o erro integral e a spike segue — isso responde à pergunta de esforço com evidência, em vez de estourar o tempo.

- **Por quê:** o objetivo é comparar bases, não garantir que ambas funcionem.
- **Alternativa descartada:** sem limite de tempo — risco de consumir a spike inteira em um único caminho.

### 3. Medição lado a lado com portas separadas

A camada/shim atuais continuam emitindo em `9881`; o client patchado emite em `9882`. Durante as medições o daemon é parado e as duas portas são gravadas por `capture_udp.py` em JSONL com timestamp monotônico. As comparações são feitas offline sobre os arquivos.

- **Por quê:** os dois emissores medem os mesmos frames no mesmo processo, o que isola a diferença de base (e não de cena); o daemon parado evita que ele consuma `9881` e evita comparar com o parse do próprio daemon.
- **Alternativas descartadas:** rodar com o daemon ativo (perde-se o pacote bruto de `9881`); rodar cada emissor em execuções separadas (a cena do jogo varia e a comparação vira ruído).

### 4. Caminho A: sink de frames crus e agregação offline

O patch do next emite um datagrama por evento de quadro (`{"kind":"present"|"acquire","t_ns":<uint64>}`) e o agregador `raw_aggregator.py` converte o JSONL cru em payloads canônicos, espelhando as regras da camada (janela ≥ 1 s, descarte de janela com gap > 250 ms, 1% low pela média dos maiores 1%, decimal com ponto).

- **Por quê:** reproduz exatamente a arquitetura proposta para o caminho A (agregação no daemon) sem tocar `service/`, e permite reprocessar a mesma captura com regras diferentes.
- **Alternativas descartadas:** agregar dentro do daemon (exigiria tipo de monitor novo em `service/` — fora de escopo); agregar no próprio client (seria o caminho B).

### 5. Caminho B: emissor canônico reaproveitando o stable

O patch do stable emite o payload de sete chaves por janela de 1 s a partir de `update_hud_info_with_frametime` e dos pontos de present (Vulkan e GL), reaproveitando `fpsmetrics`/`frametime`. A ausência de hook de acquire é registrada como custo explícito para `fps_app`, `fps_app_min` e `fg_active`; se o patch adicionar o hook, o tamanho do patch é medido como parte do custo do caminho B.

- **Por quê:** é a arquitetura proposta para o caminho B (daemon intocado) e o reaproveitamento do cálculo existente é o principal argumento a favor do stable.
- **Alternativa descartada:** recalcular tudo do zero dentro do patch — mediria o custo de reimplementar a camada, não o de reaproveitar o stable.

### 6. Build no SDK 26.08, clone no host

Clonar com o git do host (rede disponível) e compilar com `flatpak run --devel --share=network --filesystem=home --command=bash org.freedesktop.Sdk//26.08`, sem instalar nada no host.

- **Por quê:** o host não tem meson/ninja e o SDK já tem toolchain, headers e subdependências (vkroots, vk-bootstrap e spdlog vêm como subprojetos meson).
- **Alternativa descartada:** `dnf install` de toolchain no host — altera o sistema para uma investigação descartável.

### 7. Instalação nos diretórios de usuário, sem extensão Flatpak

O client patchado é instalado como manifesto próprio (`montrics-spike-next.json` / `montrics-spike-stable.json`) com `enable_environment` dedicado em `/var/home/paulo/.local/share/vulkan/implicit_layer.d/` e `/var/home/paulo/.var/app/com.valvesoftware.Steam/.local/share/vulkan/implicit_layer.d/`, e o preload GL em `/var/home/paulo/.var/app/com.valvesoftware.Steam/.local/lib/montrics-spike/` com wrapper em `/var/home/paulo/.var/app/com.valvesoftware.Steam/.local/bin/`. Nada é instalado como extensão Flatpak.

- **Por quê:** é o caminho já validado pelo `vulkan_layer/install.sh` para a camada e o shim, funciona sem `flatpak-builder` e não colide com os manifestos existentes (o `enable_environment` garante que o client do spike nunca carrega por acidente).
- **Alternativa descartada:** empacotar extensão Flatpak — `flatpak-builder` não está instalado e o esforço de empacotamento é pergunta de produção, não de escolha de base.

### 8. 32 bits: medir o custo, não compilar

A spike verifica a arquitetura dos executáveis dos jogos de teste e a disponibilidade de `org.freedesktop.Sdk.Compat.i386//26.08`, e registra o custo de um build 32 bits de cada base, sem instalar runtime nem compilar.

- **Por quê:** nenhum dos jogos de teste é sabidamente 32 bits e o SDK i386 26.08 não está instalado; o custo é o dado que a recomendação precisa, não o binário.

### 9. Frame Generation sem jogo com FG

A spike procura FG nos títulos instalados para a GPU `0x73ff`; se não houver, a detecção é avaliada por injeção sintética no agregador (razão `fps_out/fps_app`, histerese de 2 janelas) e pelo que cada base oferece hoje (next: acquire sem timestamp; stable: sem hook de acquire).

- **Por quê:** sem FG real, a única evidência honesta é a capacidade de cada base de produzir `fps_app` e `fps_out` separadamente, mais o comportamento do agregador sob stream sintético.
- **Alternativa descartada:** declarar FG "não avaliado" — a pergunta faz parte do comparativo.

### 10. Ativação por override e launch option, com backup

O caminho Vulkan é ativado por `flatpak override --user --env=...` do Steam (mesmo mecanismo já usado para `MONTRICS_LAYER_ENABLE`); o caminho GL exige launch option por jogo, alterada na UI do Steam apenas nos dois ou três títulos de teste, com os valores originais registrados em `env.md` e restaurados no fim. O `localconfig.vdf` é copiado para `backup/` antes de qualquer alteração e a restauração confere apenas as linhas `LaunchOptions`.

- **Por quê:** é o único jeito de ativar preload GL por jogo, e a restauração seletiva evita descartar alterações que o próprio Steam fez durante a spike.
- **Alternativa descartada:** `LD_PRELOAD` global no override do Steam — contaminaria todos os processos do sandbox.

### 11. Sem specs

`skip_specs: true`. A change produz evidência, não comportamento; uma delta de spec seria mesclada em `openspec/specs/` no archive e descreveria requisitos que ninguém implementou.

### 12. Convenções de evidência

Todo documento de evidência em `captures/` começa com uma linha `status: ok|parcial|nao-avaliavel`, para que a task de relatório e os checks consigam distinguir "medido" de "não deu". Cada afirmação numérica do relatório cita o arquivo de captura de origem. As capturas brutas ficam no scratch (volátil); o relatório contém os números.

## Risks / Trade-offs

- [Client patchado do next não compila sem `with_server`] → registrar `status: nao-avaliavel` com o erro; o caminho A continua avaliado no nível de hook points e dados disponíveis, e isso pesa na recomendação.
- [Dois emissores no mesmo processo alteram o frametime medido] → a comparação de valores continua válida (mesmos frames); overhead não é medido, e isso está em Non-Goals.
- [Cena do jogo varia entre janelas de 1 s] → a comparação usa janelas alinhadas das três fontes na mesma execução, com média, desvio e maior divergência.
- [Daemon não roda no host (venv quebrado, sem pip)] → a verificação do caminho B replaya os pacotes capturados pelo `VulkanFrameProvider.parse_packet` em um ambiente Python utilizável (venv recriado, que é ignorado pelo git, ou devcontainer via podman com `--network=host`); se nenhum estiver disponível, a limitação é registrada e a conclusão se apoia no contrato offline.
- [Steam sobrescrever `localconfig.vdf` durante a spike] → a restauração é feita com o cliente fechado e conferida por `diff` das linhas `LaunchOptions`.
- [Manifesto do spike ficar ativo depois da spike] → `enable_environment` dedicado mais task de limpeza que confere a ausência dos arquivos `montrics-spike-*`.
- [Upstream `next-merge` é WIP e pode ser descontinuado] → o pin e a data do HEAD entram em `cost-metrics.json`; churn e estado do branch são parte da recomendação.
- [Evidência em `/var/home/paulo/montrics-spike/` se perde em limpeza do sistema] → o relatório transcreve as medições e referencia os arquivos.

## Migration Plan

1. Preparar scratch e backups (task 1.1) antes de qualquer alteração no host.
2. Medir o baseline com a camada/shim atuais (task 2.1) antes de instalar qualquer client patchado.
3. Instrumentar e medir o caminho A e o caminho B em sequência, cada um com manifesto e ativação próprios.
4. Consolidar medições e custos, escrever o relatório.
5. Rollback: remover manifestos e bibliotecas `montrics-spike-*` dos diretórios de usuário, remover as variáveis do override do Steam, restaurar as launch options dos jogos de teste a partir do backup e conferir `git status` limpo. Como nada de produção é alterado, não há rollback de código.

## Open Questions

- A produção deve ser uma extensão Flatpak própria ou a instalação nos diretórios de usuário do sandbox (caminho usado nesta spike)? Não altera a escolha de base, apenas o custo de empacotamento.
- O upstream "next" de referência é o branch `next-merge` (WIP, HEAD de 2026-06-05) ou outro ramo/repositório? A spike fixa o commit usado e registra o churn; se o ramo for descontinuado, isso entra como risco de manutenção.
- Build 32 bits é requisito de produção? A spike mede o custo e a arquitetura dos jogos de teste, mas a recomendação final depende de saber se 32 bits precisa ser suportado.
