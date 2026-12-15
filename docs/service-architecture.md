# Arquitetura do Service

Visão geral do daemon Python em `service/`: fronteiras do processo, composição dos monitores, concorrência e o caminho até o firmware. O diagrama é Mermaid e renderiza no GitHub, VS Code e na maioria dos visualizadores Markdown.

```mermaid
flowchart TB
  subgraph EXT["Fronteiras externas"]
    VKL["Vulkan Layer (C)<br/>hook vkQueuePresentKHR<br/>fps, frametime, 1% low"]
    OS["Kernel Linux + psutil<br/>/proc, /sys/class/drm, hwmon"]
    ESP["Firmware ESP32-2432S028<br/>RX MessagePack + LVGL 320x240"]
  end

  YML[("~/.config/Montrics/config.yml")]

  subgraph DAEMON["service/daemon.py — processo Python"]
    MAIN["main()<br/>SIGINT/SIGTERM → stop()"]
    CFGM["ConfigManager<br/>config/manager.py"]
    DCFG["DaemonConfig<br/>device · hardware · monitors"]
    HM["HardwareMonitor<br/>hardware_monitor.py"]
    SD["SerialDevice<br/>device/serial_device.py"]
  end

  subgraph HMON["HardwareMonitor — composição"]
    REG["ComponentRegistry<br/>type → ComponentBuilder<br/>create_component(id, cfg, hardware)<br/>tipos: cpu · memory · gpu · network · vulkan_frame · frame_udp"]
    CM["ComponentMonitor por monitor_id<br/>thread ComponentMonitor[id]<br/>Lock · latest_data · last_ok · is_stale"]
    COMP["HardwareMonitor.components<br/>dict monitor_id → ComponentMonitor"]
    TEL["get_telemetry()<br/>snapshot ou zero do schema"]
    REG -->|"create_component(id, cfg, hardware)"| CM
    COMP --> CM
    CM --> TEL
  end

  subgraph FACT["Factories de providers"]
    FAC["build_cpu_provider · build_memory_provider<br/>build_network_provider · build_gpu_provider"]
    GPUFAC["gpu/factory.py: SO → vendor PCI → implementação<br/>AMD 0x1002 → AmdLinuxGpuProvider"]
    FALL["SO não-Linux → provedor nulo (TelemetryProvider) + WARNING"]
    FAC --> GPUFAC
    FAC --> FALL
  end

  subgraph PROV["TelemetryProvider — open() · read() · close() · schema()"]
    PCPU["LinuxCpuProvider<br/>use, clock, temp"]
    PMEM["LinuxMemoryProvider<br/>use, swap"]
    PGPU["AmdLinuxGpuProvider (AMD)<br/>gpu_id PCI fixo · use, clock, temp, vram_use, vram_shared"]
    PNET["LinuxNetworkProvider<br/>down, up"]
    PVK["FrameProvider → VulkanFrameProvider<br/>fps_app(_min), ft_app, fps_out(_min), ft_out, fg_active"]
    PUDF["FrameUdpProvider (frame_udp)<br/>UDP {pid, seq, t_ns} → FrameTelemetry no daemon"]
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
  CM -->|"read() em loop"| PVK
  CM -->|"read() em loop"| PUDF
  CM -->|"read() em loop"| PNULL

  OS --> PCPU
  OS --> PMEM
  OS --> PNET
  OS --> PGPU
  VKL -->|"JSON via UDP 127.0.0.1:9881"| PVK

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
| `daemon` | `service/daemon.py` | Bootstrap, sinais e ordem de shutdown |
| `ConfigManager` | `service/config/manager.py` | Carregar/criar `config.yml` com fallback para o default |
| `DaemonConfig` | `service/config/models.py` | Tipos de `device`, `hardware` e `monitors`, com validação |
| `HardwareMonitor` | `service/hardware_monitor/hardware_monitor.py` | Ciclo de vida dos componentes em `HardwareMonitor.components` e agregação por `monitor_id` |
| `ComponentRegistry` | `service/hardware_monitor/hardware_monitor.py` | Resolver `type` (`cpu`, `memory`, `gpu`, `network`, `vulkan_frame`, `frame_udp`) → builder via `create_component`; `frame_udp` (`port`, `pid`, `window_ms`, `fps_window_ms`, `sample_interval_ms` opcionais) valida as faixas no builder → ERROR + provedor nulo `TelemetryProvider(FrameTelemetry)` quando inválidos |
| `ComponentMonitor` | `service/hardware_monitor/component_monitor.py` | Thread, single-flight, expiração e publicação thread-safe |
| `TelemetryProvider` | `service/hardware_monitor/base.py` | Contrato `open`/`read`/`close` + `schema()`; a instância direta `TelemetryProvider(<Dataclass>)` é o provedor nulo (schema zerado) |
| Factories de providers | `service/hardware_monitor/cpu/core.py`, `memory/core.py`, `network/core.py`, `gpu/factory.py` | `build_cpu_provider`, `build_memory_provider`, `build_network_provider`, `build_gpu_provider` (gpu: SO → vendor PCI → implementação); SO não-Linux degrada com log (WARNING) + provedor nulo |
| Providers diretos | `service/hardware_monitor/cpu/linux.py`, `memory/linux.py`, `network/linux.py`, `gpu/linux_amd.py`, `frame/core.py`, `frame/vulkan_layer.py`, `frame/frame_udp.py` | `LinuxCpuProvider`, `LinuxMemoryProvider`, `LinuxNetworkProvider`, `AmdLinuxGpuProvider`, `FrameProvider` → `VulkanFrameProvider` (payload canônico de sete chaves) ou `FrameUdpProvider` (`frame_udp`: deriva frametime/FPS/1% low no daemon a partir de `{pid, seq, t_ns}`, `fg_active=False`) |
| `SerialDevice` | `service/device/serial_device.py` | Handshake, layout e envio periódico MessagePack |
| Conversores | `service/device/image_converter.py`, `font_converter.py` | Assets → buffers nativos LVGL |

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
- **Tipos de config × ids padrão:** os tipos são `cpu`, `memory`, `gpu`, `network`, `vulkan_frame`, `frame_udp`; os ids padrão continuam `cpu`, `ram`, `gpu`, `net`, `frame` (o `frame` padrão segue `vulkan_frame`, sem `frame_udp` por padrão) — payload e layouts `net.*`/`gpu.*` inalterados. Dois monitores simultâneos (inclusive `vulkan_frame` + `frame_udp` ou dois `frame_udp`) exigem portas UDP distintas.
- **Providers de frames:** `VulkanFrameProvider` (`vulkan_frame`) consome o payload canônico de sete chaves da camada antiga; `FrameUdpProvider` (`frame_udp`, `ComponentMonitor.listening` com `idle_timeout=2.0`) consome datagramas crus `{pid, seq, t_ns}` da camada de captura e publica o mesmo `FrameTelemetry` calculado no daemon. Ambos degradam para o schema zerado sem amostra quando inativos, sem `WARNING` de expiração.
- **GPU sem descoberta:** `gpu_id` é o PCI fixo configurado (vendor `0x1002` = AMD em `AmdLinuxGpuProvider`), sem descoberta; `gpu_id` vazio → provedor nulo (`TelemetryProvider`, schema zerado) + WARNING (degradação não fatal).
- **Degradação não fatal de hardware:** PCI (`gpu_id`) inválido → ERROR + provedor nulo; vendor sem suporte → WARNING + provedor nulo; em todos os casos o monitor reporta `_status:false`.
