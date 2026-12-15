# Proposal

## Why

A captura de frames atual (`vulkan_layer/`) é um emissor próprio, acoplado a uma
implementação específica de API e a um payload de janela fechada, e a spike
`mangohud-udp-client-spike` mostrou que a base MangoHud stable v0.8.4 cobre as
duas APIs (GL e Vulkan) com hooks de troca/present já maduros. Precisamos de uma
camada de captura nova, enxuta (só captura de frames, sem overlay/ImGui/HUD) e
agnóstica de tecnologia, que emita um evento por quadro apresentado, para que o
cálculo de FPS, frametime e 1% low passe a viver no daemon — em um único
`FrameProvider` Python reutilizável por qualquer produtor futuro.

## What Changes

- Nova pasta `daemon-frame-capture/` com uma camada nativa de captura de frames
  copiada do MangoHud stable v0.8.4, contendo **apenas** o caminho de captura:
  - GL: interposer de `dlsym`/carregamento da biblioteca adjacente, `elfhacks`,
    `real_dlsym`, hooks `glXSwapBuffers`, `glXSwapBuffersMscOML`,
    `glXGetProcAddress*` e `eglSwapBuffers`, mais os loaders mínimos usados por
    esses hooks.
  - Vulkan: plumbing de layer (`vkNegotiateLoaderLayerInterfaceVersion`,
    `vkCreateInstance`/`vkCreateDevice`, `vkGet*ProcAddr`, tabela de dispatch,
    swapchain) e o hook de present, sem acquire.
  - Manifesto de layer com `functions` apontando
    `vkNegotiateLoaderLayerInterfaceVersion`, licenças MIT (MangoHud) e
    zlib-style (`elfhacks`) preservadas e alterações marcadas.
  - Build de 64 e de 32 bits.
- Novo contrato de transporte: **um datagrama UDP por quadro apresentado** para
  `127.0.0.1:9881`, payload mínimo `{pid, seq, t_ns}` (relógio monotônico),
  best-effort, sem batching e sem campo de API no payload.
- Novo `FrameProvider` Python `frame_udp` em `service/hardware_monitor/frame/`,
  ao lado do `vulkan_frame` (que permanece para comparação): drena o socket UDP,
  agrupa por `pid`, calcula frametime por delta de `t_ns` com descarte de `seq`
  pulado e de delta acima de 250 ms, 1% low em janela de 10 s, FPS corrente em
  janela de 1 s e publica `FrameTelemetry` sem Frame Generation
  (`fg_active = False`, campos de app espelhando os de saída).
- Novo tipo de monitor `frame_udp` em `SUPPORTED_MONITOR_TYPES` e no registro de
  builders, com parâmetros `port`, `pid` (opcional), `window_ms`,
  `fps_window_ms` e `sample_interval_ms`; o default de `monitors` continua
  `vulkan_frame`.
- Specs: nova capability da camada de captura; deltas em `telemetry-collection`
  (provedor `frame_udp`) e `daemon-config` (novo tipo e seus parâmetros).

**Fora de escopo (explícito):** overlay/HUD/ImGui e qualquer dependência de
runtime do MangoHud; remoção ou alteração de `vulkan_layer/` e do provedor
`vulkan_frame` (permanecem intactos como base de comparação); Frame Generation
(sem hook de acquire, sem lógica app vs out); extensão Flathub (build/install
local, como em `vulkan_layer/`); Poly Bridge; ativação simultânea das duas
camadas.

## Capabilities

### New Capabilities
- `frame-capture-layer`: camada nativa (shim GL + layer Vulkan) que intercepta
  trocas de buffer e presents e emite um datagrama UDP por quadro apresentado,
  sem overlay e sem cálculo de métricas, em 32 e 64 bits.

### Modified Capabilities
- `telemetry-collection`: novo provedor de quadros `frame_udp` (drain UDP
  não-bloqueante, agrupamento por `pid`, janelas de 10 s e 1 s, 1% low, sem
  Frame Generation) e seu registro no `HardwareMonitor`.
- `daemon-config`: novo tipo de monitor `frame_udp` aceito na validação, com
  parâmetros e defaults próprios, mantendo `vulkan_frame` como default.

## Impact

- **Novo código nativo:** `daemon-frame-capture/` (fontes copiadas e reduzidas,
  `Makefile`, manifestos, script de instalação local, avisos de licença).
- **Daemon:** `service/hardware_monitor/frame/frame_udp.py` (novo),
  `service/hardware_monitor/hardware_monitor.py` (builder `frame_udp`),
  `service/config/models.py` (`SUPPORTED_MONITOR_TYPES` e validação).
- **Testes:** novos testes de unidade do provedor (stream sintético, janelas,
  gaps, perda de UDP, `N = 1000` com índice 9, `N < 100` com `fps_out_min = 0`,
  múltiplos `pid`, stale) e de config; testes
  existentes de `vulkan_frame` e do contrato de payload permanecem válidos.
- **Compatibilidade:** nenhuma mudança breaking — `vulkan_frame`, o payload
  canônico de sete chaves e `vulkan_layer/` continuam como estão. As duas
  camadas não ficam ativas ao mesmo tempo; se os dois monitores forem
  configurados, as portas precisam ser distintas.
- **Dependências de build:** apenas headers GLX/EGL/X11 e Vulkan
  (`vk_layer.h`) e `libdl`/`pthread` — sem spdlog, ImGui, dbus, wayland ou
  subprojetos Meson; `glad` só é copiado (com atribuição) se a redução GL
  exigir, e o build de 32 bits obtém as dependências i386 no host ou no SDK
  25.08 com `Sdk.Compat.i386`.
