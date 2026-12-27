## Why

O daemon sobe fora do Linux, mas CPU, RAM, rede e GPU caem no provedor nulo. A única GPU implementada é AMD via sysfs. Quem tem uma GTX, no Windows ou no Linux, não recebe telemetria de placa.

## What Changes

- O diretório de config passa a depender do host: `%APPDATA%\Montrics\config.yml` no Windows, `~/.config/Montrics/config.yml` (ou `XDG_CONFIG_HOME`) no Linux. `MONTRICS_CONFIG` vale nos dois.
- RAM e rede usam o mesmo provedor `psutil` no Linux e no Windows.
- CPU no Windows lê uso e clock pelo `psutil`. Só `socket_id: 0` publica amostra. Temperatura usa `sensors_temperatures` e, se vier vazio, a zona ACPI ou o contador PDH. Sem sensor, `temp` fica `0` com um `WARNING`.
- GPU NVIDIA entra por NVML (`nvidia-ml-py`). No Windows o id é `nvml:<índice>` (GTX típica: `nvml:0`). No Linux, `nvml:<índice>` ou o PCI com vendor `0x10de`. AMD no Linux permanece no sysfs.
- No Windows, `vram_shared` é o Shared Usage WDDM do adaptador cujo dedicado está a até 512 MB do `used` da NVML. No Linux a NVIDIA continua com `vram_shared` `0`.

## Capabilities

### New Capabilities

Nenhuma. O contrato de payload e os tipos de monitor não mudam.

### Modified Capabilities

- `telemetry-collection`: provedores de CPU, RAM e rede deixam de ser exclusivos do Linux; NVIDIA deixa de ser fabricante sem implementação.
- `daemon-config`: o caminho de `config.yml` e o diretório usado para `layout_file` relativo seguem o host.

## Impact

- Código: `daemon/montrics_daemon/hardware_monitor/` (`platform.py`, `memory/host.py`, `network/host.py`, `cpu/windows.py`, `gpu/nvml.py`, factories) e `config/manager.py`, `device/serial_device.py`.
- Dependência: `nvidia-ml-py`. A importação é preguiçosa; sem driver, o monitor NVIDIA degrada para o provedor nulo.
- Specs Linux de sysfs AMD, empacotamento `.deb`/`.rpm` e `daemon-frame-capture` permanecem.

## Out of scope

- Emissor de quadros no Windows. Fica na change `windows-frame-emitter`. O `FrameUdpProvider` não muda.
- LibreHardwareMonitor, driver de kernel e GPU Intel. Sem zona ACPI nem contador PDH, a temperatura de CPU permanece `0`.
- Serviço do Windows, instalador e alteração dos pacotes Linux.
