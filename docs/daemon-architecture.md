# Arquitetura do Daemon

Visão geral do daemon Python em `daemon/montrics_daemon/`: fronteiras do processo, composição dos monitores, concorrência e o caminho até o firmware. O diagrama é Mermaid e renderiza no GitHub, VS Code e na maioria dos visualizadores Markdown.

## Instalação e organização do pacote

O pacote `montrics-daemon` (`.deb` / `.rpm`) instala o namespace Python em `/usr/lib/montrics-daemon/montrics_daemon/`, com os subpacotes `config/`, `device/` e `hardware_monitor/`, além de `daemon.py`. Os pacotes são gerados pelos alvos `make package-daemon`, `make package` ou diretamente com `nfpm`; `make package-frame-capture` gera o pacote `montrics-daemon-frame-capture` (`.deb` / `.rpm`). As definições nfpm ficam em `daemon/packaging/nfpm/` e `daemon-frame-capture/packaging/nfpm/`, enquanto a extensão Flatpak fica em `daemon-frame-capture/packaging/flatpak/`.

Instale os artefatos gerados em `dist/` com o gerenciador da distribuição:

```bash
# Debian/Ubuntu
sudo apt install ./dist/montrics-daemon_*.deb
sudo apt install ./dist/montrics-daemon-frame-capture_*.deb

# Fedora/RHEL
sudo dnf install ./dist/montrics-daemon-*.rpm
sudo dnf install ./dist/montrics-daemon-frame-capture-*.rpm
```

Ative o serviço por usuário com:

```bash
systemctl --user enable --now montrics-daemon
```

A regra `70-montrics-serial.rules` é instalada em `/usr/lib/udev/rules.d/` e usa `uaccess` para conceder acesso à sessão local aos chips CH340/CH341, CH9102, CH343, CP210x e Espressif USB Serial/JTAG. Portanto, o acesso não depende do grupo `dialout`.

Nenhum layout de `device-layout/` é embutido no pacote `montrics-daemon`. Isso evita sobrescrever layouts personalizados do usuário. Copie o layout desejado do repositório para `~/.config/Montrics/` — por exemplo, `~/.config/Montrics/device-layout/default_320x240/layout.yml` ou `~/.config/Montrics/meu_layout/layout.yml` — ou use qualquer pasta local/rede montada. Configure `device.layout_file` em `~/.config/Montrics/config.yml`; o valor pode usar `~`, um caminho relativo a `~/.config/Montrics/` ou um caminho absoluto.

O pacote `montrics-daemon-frame-capture` instala `/usr/bin/montrics-capture-gl` e as configurações Vulkan em `/usr/share/vulkan/implicit_layer.d/`. Use `montrics-capture-gl %command%` para OpenGL ou `MONTRICS_CAPTURE_ENABLE=1 %command%` para Vulkan nas opções de execução. O método local `./daemon-frame-capture/install.sh` continua disponível para desenvolvimento, assim como a extensão Flatpak construída pelo repositório a partir de `daemon-frame-capture/packaging/flatpak/`.

```mermaid
flowchart TB
  subgraph EXT["Fronteiras externas"]
    DFC["daemon-frame-capture/ (C)<br/>buffer swap / present (OpenGL/Vulkan)<br/>UDP {pid, seq, t_ns} por quadro"]
    OS["Kernel Linux + psutil<br/>/proc, /sys/class/drm, hwmon"]
    ESP["Firmware ESP32-2432S028<br/>RX MessagePack + LVGL 320x240"]
  end

  YML[("~/.config/Montrics/config.yml")]

  subgraph DAEMON["daemon/montrics_daemon/daemon.py — processo Python"]
    MAIN["main()<br/>SIGINT/SIGTERM → stop()"]
    CFGM["ConfigManager<br/>config/manager.py"]
    DCFG["DaemonConfig<br/>device · hardware · monitors"]
    HM["HardwareMonitor<br/>hardware_monitor.py"]
    SD["SerialDevice<br/>device/serial_device.py"]
  end

  subgraph HMON["HardwareMonitor — composição"]
    REG["ComponentRegistry<br/>type → ComponentBuilder<br/>create_component(id, cfg, hardware)<br/>tipos: cpu · memory · gpu · network · frame_udp"]
    CM["ComponentMonitor por monitor_id<br/>thread ComponentMonitor[id]<br/>Lock · latest_data · last_ok · is_stale"]
    COMP["HardwareMonitor.components<br/>dict monitor_id → ComponentMonitor"]
    TEL["get_telemetry()<br/>snapshot ou zero do schema"]
    REG -->|"create_component(id, cfg, hardware)"| CM
    COMP --> CM
    CM --> TEL
  end

  subgraph FACT["Factories de providers"]
    FAC["build_cpu_provider · build_memory_provider<br/>build_network_provider · build_gpu_provider"]
    GPUFAC["gpu/factory.py: SO → id/vendor → implementação<br/>Linux AMD 0x1002 → AmdLinuxGpuProvider<br/>NVIDIA nvml:N ou vendor 0x10de → NvmlGpuProvider"]
    FALL["SO fora de Linux/Windows → provedor nulo (TelemetryProvider) + WARNING"]
    FAC --> GPUFAC
    FAC --> FALL
  end

  subgraph PROV["TelemetryProvider — open() · read() · close() · schema()"]
    PCPU["LinuxCpuProvider / WindowsCpuProvider<br/>use, clock, temp, name"]
    PMEM["PsutilMemoryProvider<br/>use, swap"]
    PGPU["AmdLinuxGpuProvider ou NvmlGpuProvider<br/>use, clock, temp, vram_use, vram_shared, name"]
    PNET["PsutilNetworkProvider<br/>down, up"]
    PUDF["FrameUdpProvider (frame_udp) — provedor único de frames<br/>UDP {pid, seq, t_ns} → FrameTelemetry no daemon"]
    PNULL["TelemetryProvider nulo<br/>schema zerado"]
  end

  subgraph SER["SerialDeviceThread"]
    LOOP["loop: conecta → handshake → layout → telemetria"]
    LAY["get_layout_payload()<br/>layout.yml + icons/fonts → buffers LVGL"]
    FRAME["encode_frame()<br/>AA 55 + uint16 + MessagePack"]
    DEC["decode_frame()<br/>device_info, ACKs, ruído ignorado"]
  end

  MAIN --> CFGM
  YML --> CFGM
  CFGM --> DCFG
  DCFG -->|"hardware: poll_interval, stale_timeout"| REG
  DCFG -->|"monitors: cpu, ram, gpu, net, frame"| REG
  MAIN -->|"start() / stop()"| HM
  MAIN -->|"start() / stop()"| SD
  HM --> REG
  HM -->|"start/stop: open(), close(), join()"| CM
  HM -->|"get_telemetry() por monitor_id"| TEL
  REG -->|"builders chamam factories"| FAC
  GPUFAC -->|"vendor 0x1002"| PGPU
  FALL --> PNULL

  CM -->|"read() em loop"| PCPU
  CM -->|"read() em loop"| PMEM
  CM -->|"read() em loop"| PGPU
  CM -->|"read() em loop"| PNET
  CM -->|"read() em loop"| PUDF
  CM -->|"read() em loop"| PNULL

  OS --> PCPU
  OS --> PMEM
  OS --> PNET
  OS --> PGPU
  DFC -->|"UDP 127.0.0.1:9881 · {pid, seq, t_ns}"| PUDF

  SD --> LOOP
  LOOP --> LAY
  LAY --> FRAME
  LOOP -->|"get_telemetry() a cada device.poll_interval"| HM
  FRAME -->|"serial 460800 bps"| ESP
  ESP -->|"device_info / ACK"| DEC
  DEC --> LOOP
```

## Componentes

| Componente | Módulo | Responsabilidade |
|---|---|---|
| `daemon` | `daemon/montrics_daemon/daemon.py` | Bootstrap, sinais e ordem de shutdown |
| `ConfigManager` | `daemon/montrics_daemon/config/manager.py` | Carregar/criar `config.yml` com fallback para o default |
| `DaemonConfig` | `daemon/montrics_daemon/config/models.py` | Tipos de `device`, `hardware` e `monitors`, com validação |
| `HardwareMonitor` | `daemon/montrics_daemon/hardware_monitor/hardware_monitor.py` | Ciclo de vida dos componentes em `HardwareMonitor.components` e agregação por `monitor_id` |
| `ComponentRegistry` | `daemon/montrics_daemon/hardware_monitor/hardware_monitor.py` | Resolver `type` (`cpu`, `memory`, `gpu`, `network`, `frame_udp`) → builder via `create_component`; `frame_udp` (`port`, `pid`, `window_ms`, `fps_window_ms`, `sample_interval_ms` opcionais) valida as faixas no builder → ERROR + provedor nulo `TelemetryProvider(FrameTelemetry)` quando inválidos |
| `ComponentMonitor` | `daemon/montrics_daemon/hardware_monitor/component_monitor.py` | Thread, single-flight, expiração e publicação thread-safe |
| `TelemetryProvider` | `daemon/montrics_daemon/hardware_monitor/base.py` | Contrato `open`/`read`/`close` + `schema()`; a instância direta `TelemetryProvider(<Dataclass>)` é o provedor nulo (schema zerado) |
| Factories de providers | `daemon/montrics_daemon/hardware_monitor/platform.py`, `cpu/core.py`, `memory/core.py`, `network/core.py`, `gpu/factory.py` | `host_os()` escolhe o provedor. CPU: Linux ou Windows. RAM e rede: `psutil` nos dois. GPU: AMD por sysfs no Linux, NVIDIA por NVML (`nvml:<índice>` ou, no Linux, PCI vendor `0x10de`). Outro SO degrada com WARNING + provedor nulo |
| Providers diretos | `cpu/linux.py`, `cpu/windows.py`, `memory/host.py`, `network/host.py`, `gpu/linux_amd.py`, `gpu/nvml.py`, `frame/frame_udp.py` | `LinuxCpuProvider`, `WindowsCpuProvider`, `PsutilMemoryProvider`, `PsutilNetworkProvider`, `AmdLinuxGpuProvider`, `NvmlGpuProvider`, `FrameUdpProvider` |
| `SerialDevice` | `daemon/montrics_daemon/device/serial_device.py` | Handshake, layout e envio periódico MessagePack |
| Conversores | `daemon/montrics_daemon/device/image_converter.py`, `font_converter.py` | Assets → buffers nativos LVGL |

## Políticas do ComponentMonitor

| Preset | `acquire_pause` | `expiry_timeout` | `log_expiry` |
|---|---|---|---|
| `polling()` | `hardware.poll_interval` | `hardware.stale_timeout` | `true` (WARNING na entrada, INFO na volta) |
| `listening()` | `0` | `2.0 s` | `false` (reset silencioso) |

## Notas de arquitetura

- **Três eixos de concorrência:** thread principal (sinais), uma thread `ComponentMonitor[<id>]` por monitor e `SerialDeviceThread`.
- **Fluxo é pull no serial, push nos providers:** cada componente atualiza seu snapshot; apenas `SerialDevice` puxa o agregado, no ritmo de `device.poll_interval`.
- **`None` não é erro:** em `read()`, significa "sem amostra nesta tentativa" (timeout UDP) e não atualiza `last_ok`. É o que separa inatividade de jogo de monitor travado.
- **Limite de payload:** só o layout tem guarda explícita (`MAX_FIRMWARE_RX_BYTES = 49152`); frames de telemetria são pequenos por construção.
- **Tipos de config × ids padrão:** os tipos são `cpu`, `memory`, `gpu`, `network`, `frame_udp`; os ids padrão continuam `cpu`, `ram`, `gpu`, `net`, `frame` (o `frame` padrão é `frame_udp`, porta `9881`) — payload e layouts `net.*`/`gpu.*` inalterados. Dois monitores de frames simultâneos exigem portas UDP distintas.
- **Providers de frames:** `FrameUdpProvider` (`frame_udp`, provedor único de frames e padrão do monitor `frame`, `ComponentMonitor.listening` com `idle_timeout=2.0`) consome datagramas crus `{pid, seq, t_ns}` da `daemon-frame-capture/` e publica o `FrameTelemetry` calculado no daemon. Degrada para o schema zerado sem amostra quando inativo, sem `WARNING` de expiração.
- **GPU sem descoberta:** no Linux, `gpu_id` PCI (`0000:03:00.0`) escolhe AMD (`0x1002`, sysfs) ou NVIDIA (`0x10de`, NVML). No Windows o id é `nvml:0` (índice NVML da GTX). `gpu_id` vazio → provedor nulo + WARNING. PCI colado num config de Windows → ERROR + provedor nulo. No Windows, `vram_shared` da NVIDIA é o Shared Usage WDDM do adaptador cujo dedicado casa com a NVML (tolerância 512 MB). No Linux esse campo da NVIDIA fica `0`.
- **CPU no Windows:** uso e clock vêm do `psutil`. Temperatura usa o sensor do `psutil` ou, na falta dele, zona ACPI / contador PDH. Sem sensor, `temp` é `0` e há um WARNING. `socket_id` diferente de `0` publica zeros.
- **FPS no Windows:** `frame_bridge/` é um processo à parte que lê o CSV do PresentMon 2 e emite o mesmo datagrama `{pid, seq, t_ns}`. `selection.py` escolhe um `pid` por vez: o da janela em foco, com ao menos 4 quadros no último segundo, ou o de mais quadros. O `FrameUdpProvider` não muda.
- **Console:** `python -m montrics_daemon.preview` usa as mesmas factories e mostra o pacote no terminal, sem serial. No Windows ele sobe a ponte; no Linux só escuta a porta UDP.
- **Nomes de hardware:** `cpu.name` e `gpu.name` têm até 20 caracteres (`hardware_monitor/names.py`). AMD no Linux usa `product_name`, depois `amdgpu.ids` e, por último, `AMD GPU`.
- **Config do host:** `MONTRICS_CONFIG` se existir; senão `%APPDATA%\Montrics\config.yml` no Windows e `$XDG_CONFIG_HOME/Montrics/config.yml` ou `~/.config/Montrics/config.yml` no Linux, mantendo um config já existente em `~/.config` enquanto não houver outro em `XDG_CONFIG_HOME`. Layouts relativos resolvem a partir desse diretório.
- **Degradação não fatal de hardware:** PCI (`gpu_id`) inválido → ERROR + provedor nulo; vendor sem suporte → WARNING + provedor nulo; em todos os casos o monitor reporta `_status:false`.
