## Context

As factories já escolhiam a implementação com `sys.platform.startswith("linux")` e, no resto, devolviam o provedor nulo. GPU lia `/sys` e só aceitava vendor `0x1002`. O config era a constante `~/.config/Montrics/config.yml`.

## Goals / Non-Goals

**Goals:**

- Um daemon, duas escolhas de host (`linux` e `windows`), feitas uma vez em `host_os()`.
- RAM e rede compartilham o algoritmo `psutil`.
- GTX lê uso, clock, temperatura e VRAM dedicada via NVML, sem alterar o schema `GpuTelemetry`.
- Config e layout relativo usam o mesmo diretório do host.

**Non-Goals:**

- Reescrever `daemon-frame-capture`.
- Unir o provedor AMD e o NVIDIA numa classe só.
- Descoberta automática de GPU ou de porta COM.

## Decisions

1. **Tabela na factory, não `if` dentro de `read()`.** `build_*_provider` importa o módulo do host só no ramo escolhido. Darwin e o resto continuam no provedor nulo com WARNING citando `sys.platform`.
2. **RAM e rede viram `PsutilMemoryProvider` e `PsutilNetworkProvider`.** O loopback somado fora da lista disponível é `lo` ou qualquer nome que comece com `loopback` (o pseudo-interface do Windows).
3. **CPU Windows é outra classe.** Não há `/sys/.../physical_package_id`. `socket_id` diferente de `0` publica zeros e um WARNING. Uso e clock vêm de `psutil.cpu_times` / `cpu_freq`. Temperatura tenta `sensors_temperatures`, depois o contador PDH em Kelvin e, uma vez, a zona ACPI em décimos de Kelvin. Sem nenhum dos dois, `temp` é `0` e um WARNING. Não há driver de kernel.
4. **NVIDIA é `NvmlGpuProvider`, aberto na construção.** `nvmlInit` que falha (pacote ausente ou driver ausente) vira WARNING e provedor nulo, sem derrubar o daemon. `close()` chama `nvmlShutdown`. No Windows, `vram_shared` casa o `used` da NVML com `GPU Adapter Memory\Dedicated Usage` (tolerância 512 MB) e publica o `Shared Usage` desse adaptador, em MB. No Linux esse contador não existe e o campo fica `0`.
5. **Gramática de `gpu_id`.** Linux: `nvml:<índice>` ou PCI. PCI `0x1002` → AMD sysfs; `0x10de` → NVML pelo bus id; outro vendor → WARNING. Windows: só `nvml:<índice>`; um PCI é ERROR. Vazio continua WARNING nos dois.
6. **`resolve_config_path()` é chamado na hora.** `MONTRICS_CONFIG` vence. Senão APPDATA no Windows e XDG ou `~/.config` no Linux. O `SerialDevice` resolve layout relativo nesse diretório, não num `~/.config` fixo.

## Risks / Trade-offs

- [NVML ausente na máquina AMD] → import só no ramo NVIDIA; a falha degrada um monitor.
- [Config Linux com `XDG_CONFIG_HOME` agora é honrado] → quem já tem o arquivo só em `~/.config` continua lendo dele. `MONTRICS_CONFIG` desambigua.
- [Testes de diretório PCI no Windows] → NTFS recusa `:` no nome. A escolha de vendor é testada com `isdir`/`open` simulados; a leitura real do sysfs AMD continua no Linux.

## Migration Plan

No `config.yml` da GTX, trocar `gpu_id` para `nvml:0`. No Windows, apontar `device.serial_port` para `COMx`. Quem já usa AMD no Linux não muda o id PCI.

## Open Questions

Nenhuma para este corte. O emissor de FPS no Windows fica para outra change.
