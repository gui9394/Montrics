# telemetry-collection Specification

## Purpose

Coleta periódica de métricas de CPU, RAM, GPU, VRAM e taxa de quadros no host Linux pelo `HardwareMonitor`.

## Requirements

### Requirement: Coleta de telemetria de CPU e RAM no Linux
O `LinuxCpuProvider` SHALL coletar uso de CPU (%), frequência (MHz), temperatura (°C) e uso de RAM (bytes) via `psutil` e fallbacks de `sysfs`/`/proc/cpuinfo`.

#### Scenario: Leitura de temperatura com drivers conhecidos
- **WHEN** `psutil.sensors_temperatures()` expõe drivers de CPU suportados (`coretemp`, `k10temp`, `zenpower`, entre outros)
- **THEN** o provedor prioriza rótulos de pacote (`package id`, `tctl`, `tdie`, `tccd1`) e recorre a `/sys/class/thermal/thermal_zone*` em caso de ausência

### Requirement: Descoberta e coleta de GPU AMD no Linux
O `GpuMonitor` com `AmdLinuxGpuDeviceFinder` SHALL descobrir GPUs AMD em `/sys/class/drm/card*/device`, validar `gpu_id` quando houver múltiplas GPUs e coletar uso, clock, temperatura e memória usada.

#### Scenario: Múltiplas GPUs sem `gpu_id` configurado
- **WHEN** mais de uma GPU AMD é detectada e `gpu_id` está vazio
- **THEN** o `GpuMonitor` registra os PCI Bus IDs disponíveis e lança `ValueError`

### Requirement: Recepção de telemetria de quadros via UDP
O `VulkanFrameMonitor` SHALL escutar pacotes JSON via socket UDP em `127.0.0.1:9881` (ou porta em `MONTRICS_LAYER_PORT`), suportando fallback para números decimais formatados com vírgula e resetando métricas para zero após 2 segundos sem pacotes.

#### Scenario: Payload UDP com vírgula decimal
- **WHEN** um pacote UDP chega com campos numéricos usando vírgula decimal (ex.: `"ft_app":603,68`)
- **THEN** o `VulkanFrameMonitor` sanitiza e interpreta corretamente os valores numéricos sem descartar o pacote

#### Scenario: Timeout de inatividade de jogo
- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `get_telemetry()` redefine `fps_app`, `fps_out` e frametimes para zero, `fps_*_min` para `-1` e `fg_active` para `False`

### Requirement: Seleção de provedor de quadros em tempo de inicialização
O monitor de hardware SHALL instanciar `VulkanFrameMonitor` quando `frame_source` for `"vulkan"` e `MangoHudFrameMonitor` quando `frame_source` for `"mangohud"`, recorrendo a `"vulkan"` com aviso no log caso um valor desconhecido seja informado.

#### Scenario: Inicialização com MangoHud configurado
- **WHEN** o monitor de hardware é inicializado com `frame_source = "mangohud"`
- **THEN** a coleta de quadros utiliza `MangoHudFrameMonitor` e encerra sua thread ao chamar `stop()`

### Requirement: Sincronização thread-safe nos monitores de quadros
Os provedores `VulkanFrameMonitor` e `MangoHudFrameMonitor` SHALL proteger atualizações, leituras e expiração por timeout das métricas de quadros com exclusão mútua para evitar estados parciais entre threads.

#### Scenario: Leitura concorrente durante atualização e timeout
- **WHEN** a thread receptora atualiza métricas simultaneamente à chamada de leitura periódica pelo monitor de hardware
- **THEN** o snapshot retornado contém métricas consistentes de um único estado sem mistura entre pacotes ou reset parcial
