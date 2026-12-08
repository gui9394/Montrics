## MODIFIED Requirements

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
