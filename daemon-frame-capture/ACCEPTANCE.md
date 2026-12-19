# Aceite em jogo — `daemon-frame-capture`

Data: 2026-12-14; atualizado em 2026-12-15.

Camada nova instalada com `HOME=/var/home/paulo bash daemon-frame-capture/install.sh --install-only`
(manifestos com `implementation_version`/`description`, libs 64/32 em
`~/.local/lib/montrics-capture/lib/`, wrapper `montrics-capture-gl`).
Steam Flatpak com as launch options dos jogos apontando para
`/var/home/paulo/.local/bin/montrics-capture-gl %command%` (GL) e
`MONTRICS_CAPTURE_ENABLE=1 %command%` (VK). A camada antiga (`vulkan_layer/`)
permanece instalada para comparação.

## Resultado por jogo

| Jogo | API | Resultado | Evidência |
|---|---|---|---|
| Counter-Strike 2 (730) | Vulkan | **ok** | 3.716 datagramas novos em 70 s (`pid 674`, `seq 1..3716`, sem lacunas, 0 inválidos) em `/tmp/dfc-cs2-new.jsonl`; `FrameAggregator.sample()`: `fps_out=64`, `ft_out=16.0`, `fps_out_min=34`, `fps_app=64`, `fg_active=False`. Camada antiga simultânea na porta distinta 9882 (`MONTRICS_LAYER_PORT=9882`): 57 datagramas canônicos de 7 chaves (`/tmp/dfc-cs2-old.jsonl`), `fps_out` mediano 64, `ft_out` mediano 16,15, `fps_out_min` mediano 42 (último 61). |
| TowerFall (251470) | OpenGL (GLX/SDL) | **ok** | 1.980 datagramas válidos em 20 s (`pid 674`, `seq 1..1980`, sem lacunas, 0 inválidos) em `/tmp/dfc-towerfall.jsonl`; `FrameAggregator.sample()`: `fps_out=179`, `ft_out=5.46`, `fps_out_min=58`, `fps_app=179`, `ft_app=5.46`, `fg_active=False`. Validado com o build final sem instrumentação. |
| Plague Inc (246620) | OpenGL/Unity (GLX) | **ok** | 1.987 datagramas em 25 s (`pid 677`, `seq 1..1987`, sem lacunas, 0 inválidos) em `/tmp/dfc-plague.jsonl`; `FrameAggregator.sample()`: `fps_out=165`, `ft_out=6.61`, `fps_out_min=148`, `fps_app=165`, `ft_app=6.61`, `fg_active=False`; provedor `frame_udp` ao vivo: 12 amostras em 6 s, `fps_out≈180`, `ft_out≈5,5–5,6`, `fps_out_min≈175–177`. |
| Overcooked! 2 (728880) | OpenGL/Unity (GLX) | **ok** | 4.428 datagramas em 30 s (`pid 678`, `seq 1..4428`, sem lacunas, 0 inválidos) em `/tmp/dfc-overcooked.jsonl`; `FrameAggregator.sample()`: `fps_out=180`, `ft_out=5.54`, `fps_out_min=156`, `fps_app=180`, `ft_app=5.54`, `fg_active=False`. |

## Validação em lote — 2026-12-15

Testes adicionais com o build final instalado. GL via `montrics-capture-gl`
(shim após o `gameoverlayrenderer.so`); Sonic Generations via
`MONTRICS_CAPTURE_ENABLE=1` (Proton/DXVK). Capturas em
`/tmp/dfc-batch-*.jsonl`; métricas com `FrameAggregator` do daemon.

| Jogo | API/arquitetura | Resultado | Evidência |
|---|---|---|---|
| Overcooked! 2 (728880) | GL, nativo | **ok** | 3.460 datagramas, `pid 674`, `seq 1..3460`, sem lacunas; `fps_out=180`, `ft_out=5.56`, `fps_out_min=150`, `fg_active=False` |
| Sonic Generations (71340) | Vulkan/Proton (PE32) | **ok, com ressalva** | 899 datagramas novos válidos + 14 datagramas antigos de 7 chaves descartados; `seq 2367..3265` sem lacunas; `fps_out=60`, `ft_out=17.62`, `fps_out_min=53`; Steam abriu diálogo de confirmação antes de iniciar (captura começou com o jogo já rodando) |
| Poly Bridge (367450) | GL/Unity, nativo | **bloqueado (jogo)** | 0 datagramas; processo sai imediatamente; `Player.log` termina em `double free or corruption (out)`. Reproduz com `LaunchOptions` vazio (sem camada), então é falha pré-existente do jogo/Unity, não da camada |
| Rocket League (252950) | GL, nativo 64 bits | **ok, com ressalva** | 950 datagramas, `pid 1575`, `seq 3..952` sem lacunas (os dois primeiros quadros ocorreram antes da captura); `fps_out=62`, `ft_out=14.91`, `fps_out_min=52`; Steam abriu diálogo/interstitial de inicialização antes do processo |
| Super Meat Boy (40800) | GL, nativo amd64 | **ok** | 1.538 datagramas, `pid 1795`, `seq 1..1538`, sem lacunas; `fps_out=91`, `ft_out=11.01`, `fps_out_min=83` |
| Trine 2 (35720) | GL, nativo 32 bits | **ok** | 414 datagramas, `pid 2131`, `seq 1..414`, sem lacunas; `fps_out=30`, `ft_out=32.59`, `fps_out_min=29`; exercitou `trine2_linux_32bit` e o shim/GL lib 32 bits; launcher precisou ser iniciado |
| Portal 2 (620) | GL, nativo 32 bits | **ok** | 4.294 datagramas, `pid 2328`, `seq 1..4294`, sem lacunas; `fps_out=180`, `ft_out=5.59`, `fps_out_min=98`; janela `PORTAL 2 - OpenGL`; exercitou o shim/GL lib 32 bits |
| DOOM (379720), Street Fighter V (310950) | — | não testados | Excluídos pelo usuário por tamanho de download nesta rodada |

- Overcooked! 2 e Poly Bridge ficaram com launch options apontando para o
  wrapper novo; o Poly Bridge foi testado também com `LaunchOptions` vazio
  para isolar a falha.
- A falha do Poly Bridge não tem relação com a camada: o mesmo
  `double free or corruption (out)` ocorre sem `LD_PRELOAD`/launch option.
- Sonic Generations e Rocket League exigiram confirmação em diálogo do Steam
  antes de criar o processo; depois de confirmados, emitiram normalmente.
- A variante 32 bits do shim/GL foi validada em Trine 2 e Portal 2.

## Divergências esperadas

- O 1% low do `frame_udp` usa janela de 10 s e o quantil único do MangoHud
  stable (`idx = floor(0.01*N)-1`, `1000/sorted[idx]`, `N < 100` → 0); a camada
  antiga usa janela de 1 s e média dos maiores 1%. No CS2 com as duas camadas
  simultâneas (nova na 9881, antiga na 9882), `fps_out` e `ft_out` ficaram
  próximos (64 / 16,0 vs. 64 / 16,15) e o 1% low divergiu como esperado:
  34 no novo contra mediana 42 (último 61) no antigo.
- Frame Generation não é suportado: `fg_active=False`, `fps_app=fps_out`,
  `fps_app_min=fps_out_min`, `ft_app=ft_out`.

## Verificações executadas

- `pillow`/testes: suíte Python afetada com `poetry -C daemon run pytest`:
  **161 passed** (inclui `test_frame_udp_frames.py`, `test_frame_udp_metrics.py`,
  `test_frame_udp_provider.py`, `test_frame_udp_registry.py`).
- Build 64 e 32 bits: `make -C daemon-frame-capture 64` e `32`; 3 `.so` ELF 64 e
  3 `.so` ELF 32 (`BUILD32.md` com `status: ok`; `gcc-multilib`/`g++-multilib`
  instalados no host).
- Manifestos Vulkan: `implementation_version`/`description` corrigidos após o
  loader rejeitar os manifestos sem esses campos; CS2 carregou a layer e emitiu.
- `glxgears` (GLX host): 820 datagramas em 5 s com o shim + GL lib novos.
- TowerFall e Plague Inc pela Steam com o build final (sem debug) e o wrapper
 corrigido: 1.980 e 1.987 datagramas, `seq` contínuo, 0 inválidos; os
 valores de `fps_out`/`ft_out` estão na tabela acima.
- `sh -n daemon-frame-capture/montrics-capture-gl` ok; `make` 64/32 final ok;
 `ConfigManager('/var/home/paulo/.config/Montrics/config.yml').load()`
 devolve `frame: frame_udp`.
- CS2 com a camada nova na 9881 e a antiga na 9882 (`MONTRICS_CAPTURE_PORT=9881
 MONTRICS_LAYER_PORT=9882`): 3.716 datagramas novos + 57 antigos, sem quedas;
 launch options do CS2 restauradas ao original depois do teste.

## Causa raiz e correção do bloqueio GL

- O processo `steam-launch-wrapper` girava em estado `R` com ~99,6% de CPU,
  sem filho/reaper (spin em user space), sem chegar às constructors do shim.
- Com debug em arquivo (removido ao final) e o wrapper sem `LD_PRELOAD`
  pré-existente, o shim carregava (`shim.ctor`) e o jogo rodava: 1.980
  datagramas em TowerFall.
- O ambiente do Steam já traz
  `LD_PRELOAD=.../steamrt64/gameoverlayrenderer.so:.../steamrt32/gameoverlayrenderer.so`.
  Com o nosso shim **anteposto** a esse valor (comportamento antigo do
  wrapper), o loader girava antes das constructors. Com o shim **acrescentado
  ao final** do `LD_PRELOAD` existente, a cadeia sobe, o overlay é preservado
  e os hooks GL emitem normalmente.
- Não era dependência dos binários do Flathub/MangoHud stable: o nosso
  próprio shim + `libmontrics_capture_gl.so` funcionam com o build final. A
  correção está em `daemon-frame-capture/montrics-capture-gl`: o shim passou
  a ser acrescentado ao final de `LD_PRELOAD` em vez de prependido.
- O `frame_udp` foi ativado em `~/.config/Montrics/config.yml`
  (`frame: {type: frame_udp, port: 9881}`; backup em
  `/tmp/config.yml.dfc-before-frame-udp.bak`); o provedor ao vivo foi validado
  em Plague Inc com 12 amostras em 6 s. A serial/daemon não foi iniciada
  nesta rodada; a validação do provedor usou `FrameUdpProvider` e
  `FrameAggregator` do próprio daemon.

## Smoke do daemon com a serial — 2026-12-15

**Resultado: passou** (execução de 15 s com `timeout --signal=TERM 15s`, sem
erros; placa conectada e layout aceito).

- Comando executado em `daemon/`:
  `HOME=/var/home/paulo timeout --signal=TERM 15s .venv/bin/python daemon.py`
  (log em `/tmp/montrics-daemon-smoke2.log`).
- Configuração carregada de `/var/home/paulo/.config/Montrics/config.yml`
  (`serial_port=/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`,
  monitores `cpu`, `ram`, `gpu`, `net`, `frame`; `frame_udp` na porta 9881).
- Linhas de log observadas:
  - `Frame UDP listener bound to UDP port 9881`
  - `Entering SerialDevice worker loop.`
  - `Successfully connected to device on port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`
  - `Device info: {'type': 'device_info', 'device': 'Montrics', 'protocol': '2.1', 'screen': {'rotation': 'landscape', 'width': 320, 'height': 240}, 'widgets': ['label', 'image', 'chart', 'box', 'bar']}`
  - `Loaded dynamic layout from .../layouts/grid_6_320x240/layout.yml with 51 widgets`
  - `Layout ACK from device: {'type': 'layout_ack', 'status': 'ok', 'widgets_count': 51, 'free_heap': 174260}`
  - `Montrics Daemon running. Press Ctrl+C to exit.`
- Critérios de falha ausentes: nenhum `ERROR`, `Handshake failed` ou
  `Could not connect` no log.
- Rotação: `landscape` na placa já coincidia com o `config.yml`; não houve
  gravação de rotação durante o smoke.
- Estado final: `pgrep -af daemon.py` sem processo; porta UDP 9881 livre.
- Observação: a primeira tentativa, no shell do agente com
  `HOME=/var/home/paulo/Desenvolvimento`, carregou o `config.yml` default em
  `/var/home/paulo/Desenvolvimento/.config/Montrics/config.yml`
  (`serial_port` vazio) e não conectou (`Successfully connected`/`Device
  info:` ausentes), sem linhas `ERROR`; causa era o `HOME` divergente, não o
  daemon. A causa foi resolvida executando com `HOME=/var/home/paulo` (sem
  alterar o `config.yml` do usuário) e o smoke passou na segunda tentativa.

## Validação EGL/Wayland — egl-wayland-coverage (2026-12-15)

Sessão Wayland ativa (`XDG_SESSION_TYPE=wayland`,
`WAYLAND_DISPLAY=wayland-0`), sem jogo. Harness construído com
`make -C daemon-frame-capture egl_damage_harness`; captura com
`capture_frames.py --port 9881`.

- **Com a camada ativa** (`MONTRICS_CAPTURE_GL_ENABLE=1` e
  `LD_PRELOAD=daemon-frame-capture/libmontrics_capture_shim.so`):
  `KHR ok=32/32 EXT ok=32/32`; `/tmp/dfc-egl-damage-final.jsonl` com exatamente
  **64 datagramas**, `pid 1392785`, `seq` de **1 a 64**, zero lacunas,
  chaves `{pid, seq, t_ns}`.
- **Opt-out** (`MONTRICS_CAPTURE_GL_DISABLE=1` com o mesmo `LD_PRELOAD`):
  `KHR ok=32/32 EXT ok=32/32` e **0 datagramas**
  (`/tmp/dfc-egl-disable-final.jsonl`).
- **Sem `LD_PRELOAD`**: `KHR ok=32/32 EXT ok=32/32` e **0 datagramas**
  (`/tmp/dfc-egl-nopreload-final.jsonl`).
- **Sanidade real**: `es2gears_wayland` sob o shim (timeout intencional de
  4 s) emitiu **668 datagramas** (`pid 1392084`, `seq` 1..668, sem stderr);
  `/tmp/dfc-egl-es2gears.jsonl`.
- **32 bits**: `egl_damage_harness_32` é ELF 32-bit e compila; a execução
  falha neste host porque `libEGL.so.1` i386 não está instalado
  (`dlopen` ausente), registrado em `BUILD32.md`. O build 32 bits da camada
  e do harness continua `status: ok`.
- O harness usa superfície **pbuffer** porque uma window surface sem
  `xdg_shell` trava no `eglMakeCurrent` desta Mesa; a janela Wayland real é
  coberta pelo `es2gears_wayland`.

## Conclusão

`frame_udp` e a layer Vulkan estão validados de ponta a ponta no CS2,
incluindo a comparação com a camada antiga em porta distinta. A captura
OpenGL foi validada pela cadeia do Steam em TowerFall (GLX/SDL), Plague Inc
e Overcooked! 2 (Unity/GLX) com o build final e o wrapper corrigido (shim ao
final do `LD_PRELOAD` depois do `gameoverlayrenderer.so`). O aceite em jogo
(task 6.2) está aprovado.

Na validação em lote, Super Meat Boy, Trine 2, Portal 2, Rocket League e
Sonic Generations também emitiram; Trine 2 e Portal 2 validaram a variante
32 bits. Poly Bridge continua com crash pré-existente do Unity
(`double free or corruption`), reproduzido sem a camada.

## Aceite da extensão Flatpak — frame-capture-flatpak-extension (2026-12-15)

**Build e instalação**

- Comando de build usado: `make frame-capture-flatpak-build` no host, que
  executa `flatpak-builder` via `org.flatpak.Builder`
  (`--force-clean --user --default-branch=26.08 --install-deps-from=flathub`)
  usando o manifest versionado
  `daemon-frame-capture/packaging/flatpak/org.freedesktop.Platform.VulkanLayer.MontricsCapture.yml`.
  O repositório local é exportado em `daemon-frame-capture/build/flatpak/repo`
  e o diretório de build fica fora do git.
- Extensão instalada no Flatpak de usuário a partir do repositório local:
  `flatpak remote-add --user --no-enumerate --no-gpg-verify montrics-capture-local "file://$PWD/daemon-frame-capture/build/flatpak/repo"`
  e `flatpak install --user -y --noninteractive montrics-capture-local org.freedesktop.Platform.VulkanLayer.MontricsCapture//26.08`.
- Ref instalado: `runtime/org.freedesktop.Platform.VulkanLayer.MontricsCapture/x86_64/26.08`,
  origem `montrics-capture-local`, ramo `26.08`. Dentro do sandbox do Steam
  Flatpak a extensão aparece em `/usr/lib/extensions/vulkan/MontricsCapture`
  (prefixo do `runtime`), com:
  - `lib/x86_64-linux-gnu/` e `lib/i386-linux-gnu/` contendo
    `libmontrics_capture_shim.so`, `libmontrics_capture_gl.so` e
    `libmontrics_capture_vk.so` (sem sufixo `_32`);
  - `bin/montrics-capture-gl` executável;
  - `share/vulkan/implicit_layer.d/montrics_capture_extension.json` e
    `montrics_capture_extension_32.json`, mesclados pelo runtime em
    `/usr/lib/extensions/vulkan/share/vulkan/implicit_layer.d/`, com
    `library_path` absoluto e `enable_environment: MONTRICS_CAPTURE_ENABLE=1`.

**Resultado por jogo / ativação**

| Jogo / alvo | API | Resultado | Evidência |
|---|---|---|---|
| Counter-Strike 2 (730) | Vulkan, Steam Flatpak + extensão | **ok** | Com a launch option `MONTRICS_CAPTURE_ENABLE=1 %command%`, o jogo iniciou e as métricas de quadros passaram a aparecer no display Montrics (confirmação visual do usuário). A ativação global equivalente do Vulkan foi aplicada com `flatpak override --user --env=MONTRICS_CAPTURE_ENABLE=1 com.valvesoftware.Steam` e também passa a valer para os jogos iniciados pelo Steam Flatpak. |
| Steam Flatpak + shim OpenGL da extensão | OpenGL/EGL/GLX, Steam Flatpak + extensão | **ok, com ressalva** | Com o override global `LD_PRELOAD=/usr/lib/extensions/vulkan/MontricsCapture/$LIB/libmontrics_capture_shim.so` e `MONTRICS_CAPTURE_GL_ENABLE=1`, a captura passou a ser emitida dentro do sandbox do Steam (confirmação do usuário), incluindo quadros da própria interface do Steam. O wrapper absoluto `/usr/lib/extensions/vulkan/MontricsCapture/bin/montrics-capture-gl` foi verificado: preserva `LD_PRELOAD` existente acrescentando o shim ao final, exporta `MONTRICS_CAPTURE_GL_ENABLE=1` e faz `exec "$@"`. A variante 32 bits do shim/GL continua coberta pelo layout da extensão e pelo aceite anterior da camada (`Trine 2`, `Portal 2`). |

**Prefixo do Steam**

- A limpeza manual dos resíduos antigos em
  `~/.var/app/com.valvesoftware.Steam/.local` foi executada em 2026-12-15:
  removidos os diretórios `lib/montrics/` e `lib/montrics-capture/`, os
  arquivos `bin/montrics-capture-gl`, `bin/montrics-gl`,
  `share/vulkan/implicit_layer.d/montrics_capture*.json`,
  `share/vulkan/implicit_layer.d/montrics_telemetry*` e os symlinks antigos
  de `pressure-vessel`; `steamoverlay_*` e `steamfossilize_*` permaneceram
  intactos.
- Depois do build/instalação da extensão e do uso pelo Steam, não há arquivos
  Montrics próprios em `~/.var/app/com.valvesoftware.Steam/.local`. Os únicos
  caminhos com `montrics` encontrados são symlinks efêmeros criados pelo
  próprio runtime do Steam (`pressure-vessel`) sob
  `share/Steam/steamapps/common/SteamLinuxRuntime_*/var/tmp-*/usr/lib/pressure-vessel/overrides/...`
  e `share/Steam/steamrt64/pv-runtime/...`, apontando para
  `/run/parent/usr/lib/extensions/vulkan/MontricsCapture/lib/...`; não são
  criados pelo `install.sh` nem fazem parte do prefixo do app.

**Bloqueios e observações**

- Não houve coleta adicional de arquivo JSONL com `capture_frames.py` nesta
  rodada de extensão; a continuidade de `seq` e o contrato
  `{pid, seq, t_ns}` são os mesmos já validados na camada nova e o aceite no
  display foi confirmado pelo usuário. A validação visual do CS2 usou a
  launch option Vulkan; o OpenGL foi validado pelo shim da extensão no
  sandbox do Steam via override global.
- O override global de OpenGL captura também a interface do Steam (efeito
  esperado de `MONTRICS_CAPTURE_GL_ENABLE=1` no sandbox inteiro). A ativação
  automática restrita a processos de jogo e o wrapper por jogo continuam as
  opções documentadas; a automação do OpenGL fica como follow-up.
- O CS2 exige a extensão instalada e a variável de ativação
  (`MONTRICS_CAPTURE_ENABLE=1` por launch option ou override global); sem
  ela a layer implícita não é carregada.
