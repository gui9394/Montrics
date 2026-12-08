# telemetry-collection Specification

## Purpose

Coleta periódica de métricas de CPU, RAM, GPU, VRAM e taxa de quadros no host Linux pelo `HardwareMonitor`.

## Requirements

### Requirement: Coleta de telemetria de CPU e RAM no Linux
O `LinuxCpuProvider` SHALL coletar uso de CPU (%), frequência (MHz), temperatura (°C), uso de RAM (bytes) e uso de memória swap (bytes) via `psutil` e fallbacks de `sysfs`/`/proc/cpuinfo`.

#### Scenario: Leitura de temperatura com drivers conhecidos
- **WHEN** `psutil.sensors_temperatures()` expõe drivers de CPU suportados (`coretemp`, `k10temp`, `zenpower`, entre outros)
- **THEN** o provedor prioriza rótulos de pacote (`package id`, `tctl`, `tdie`, `tccd1`) e recorre a `/sys/class/thermal/thermal_zone*` em caso de ausência

#### Scenario: Coleta de memória RAM e Swap em uso
- **WHEN** `LinuxCpuProvider.get_telemetry()` consulta `psutil.virtual_memory()` e `psutil.swap_memory()`
- **THEN** `ram_bytes` retorna `virtual_memory().used` e `ram_swap_bytes` retorna `swap_memory().used` em bytes (ou `0` em caso de falha ou ausência de swap)

### Requirement: Descoberta e coleta de GPU AMD no Linux
O `GpuMonitor` com `AmdLinuxGpuDeviceFinder` SHALL descobrir GPUs AMD em `/sys/class/drm/card*/device`, validar `gpu_id` quando houver múltiplas GPUs e coletar uso, clock, temperatura, VRAM dedicada usada e memória compartilhada (GTT) usada em campos separados.

#### Scenario: Múltiplas GPUs sem `gpu_id` configurado
- **WHEN** mais de uma GPU AMD é detectada e `gpu_id` está vazio
- **THEN** o `GpuMonitor` registra os PCI Bus IDs disponíveis e lança `ValueError`

#### Scenario: Separação entre VRAM dedicada e memória compartilhada (GTT)
- **WHEN** `AmdLinuxGpuDevice` lê `mem_info_vram_used` (`4294967296`) e `mem_info_gtt_used` (`1073741824`) no sysfs
- **THEN** `vram_bytes` contém exclusivamente `4294967296` (dedicada) e `vram_shared_bytes` contém `1073741824` (compartilhada/GTT) sem pré-somá-los

### Requirement: Recepção de telemetria de quadros via UDP
O `VulkanFrameMonitor` SHALL escutar pacotes JSON via socket UDP em `127.0.0.1:9881` (ou porta em `MONTRICS_LAYER_PORT`), inicializar e usar `0` como valor padrão para `fps_app_min` e `fps_out_min`, garantir valores não negativos (`>= 0`) caso campos ausentes ou negativos cheguem no payload UDP, suportar fallback para números decimais formatados com vírgula e resetar todas as métricas (incluindo `fps_app_min` e `fps_out_min`) para `0` após 2 segundos sem pacotes.

#### Scenario: Payload UDP com vírgula decimal
- **WHEN** um pacote UDP chega com campos numéricos usando vírgula decimal (ex.: `"ft_app":603,68`)
- **THEN** o `VulkanFrameMonitor` sanitiza e interpreta corretamente os valores numéricos sem descartar o pacote

#### Scenario: Estado inicial e campos omitidos ou negativos no payload UDP
- **WHEN** `VulkanFrameMonitor` ou `FrameTelemetry` é instanciado antes de qualquer pacote UDP, ou recebe um JSON sem `fps_app_min`/`fps_out_min` ou com valores negativos (ex.: `-1`)
- **THEN** `get_telemetry()` retorna `fps_app_min = 0` e `fps_out_min = 0` (ou valor inteiro `>= 0` enviado) sem propagar `-1`

#### Scenario: Timeout de inatividade de jogo
- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `get_telemetry()` redefine `fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` para `0` e `fg_active` para `False`

### Requirement: Sincronização thread-safe nos monitores de quadros
O provedor `VulkanFrameMonitor` SHALL proteger atualizações, leituras e expiração por timeout das métricas de quadros com exclusão mútua para evitar estados parciais entre threads.

#### Scenario: Leitura concorrente durante atualização e timeout
- **WHEN** a thread receptora atualiza métricas simultaneamente à chamada de leitura periódica pelo monitor de hardware
- **THEN** o snapshot retornado contém métricas consistentes de um único estado sem mistura entre pacotes ou reset parcial

### Requirement: Coleta de taxa de transferência de rede no Linux
O provedor de rede do `HardwareMonitor` SHALL medir e somar as taxas instantâneas de recepção (download) e transmissão (upload) em bytes por segundo exclusivamente das interfaces especificadas na lista `net_interface`, usando deltas monotônicos via `psutil` e retornando `0` na primeira amostra, após reinício de contador ou quando `net_interface` estiver vazia (registrando aviso no log com as interfaces detectadas).

#### Scenario: Agregação apenas das interfaces configuradas
- **WHEN** `net_interface = ["enp4s0", "wlp5s0"]` e o intervalo de `2,0` segundos registra tráfego em `enp4s0`, `wlp5s0`, `lo` e `docker0`
- **THEN** o snapshot de rede soma apenas `enp4s0` e `wlp5s0` para calcular `rx_bytes_per_sec` e `tx_bytes_per_sec`, ignorando `lo`, `docker0` e demais interfaces fora da lista

#### Scenario: Configuração vazia ou reset de contador
- **WHEN** `net_interface = []` ou o contador de uma interface configurada diminui após reset da interface
- **THEN** o provedor registra `WARNING` listando as interfaces disponíveis (quando `net_interface = []`) e retorna `0` sem interromper o daemon nem produzir valores negativos
