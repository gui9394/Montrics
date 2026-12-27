## Why

No Windows o daemon já calcula FPS a partir de datagramas UDP, mas ninguém envia esses datagramas. A `daemon-frame-capture` depende de GLX, EGL e `LD_PRELOAD`, e não porta para o desktop.

## What Changes

- Um processo à parte, `python -m montrics_daemon.frame_bridge`, inicia o PresentMon 2 com `--output_stdout` e `--exclude_dropped`.
- Cada quadro exibido pela origem vira um datagrama `{"pid","seq","t_ns"}` em `127.0.0.1:9881`.
- A origem é o processo da janela em foco; sem quadros em foco, o processo com mais FPS.
- `dwm.exe` e o shell do Windows não entram. `MONTRICS_FRAME_PROCESS` restringe a um executável.
- O `FrameUdpProvider` e o firmware não mudam. O shim Linux não muda.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `frame-capture-layer`: passa a exigir o emissor Windows ao lado do shim Linux, sem alterar o contrato do datagrama.

## Impact

- Código: `daemon/montrics_daemon/frame_bridge/`. O daemon não inicia esse processo.
- Dependência externa: o executável PresentMon 2, apontado por `--presentmon` ou `MONTRICS_PRESENTMON`. Não vai no repositório.
- Sem PresentMon, ou sem um processo apresentando quadros, o FPS permanece `0`.

## Out of scope

- Alterar `frame/frame_udp.py`, o agregador ou o firmware.
- Escolher a origem por foco no Linux.
- Portar `daemon-frame-capture`, Flatpak ou o shim GLX/Vulkan.
- Instalar o PresentMon pelo daemon ou pelo CI. O CI não tem GPU nem jogo.
- Separar FPS de Frame Generation. `fps_app` continua cópia de `fps_out`.
