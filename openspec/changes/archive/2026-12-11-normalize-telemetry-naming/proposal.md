# Proposal

## Why

Cada provedor de polling tem duas camadas: um wrapper público (`CpuMonitor`) que implementa `TelemetryProvider` e um leitor de plataforma (`LinuxCpuProvider`) que faz a coleta real. O wrapper só escolhe a plataforma e repassa `acquire()`, o que duplica o contrato e criou a ambiguidade entre `*Monitor`, `*Provider` e `*Reader`. Com o alvo Linux e uma única implementação por componente, a camada intermediária não se paga.

No GPU, a descoberta dinâmica existe para auto-selecionar a única GPU, listar PCI IDs no erro e mapear o id para o sysfs. Com `gpu_id` fixo, só o mapeamento é necessário: `/sys/bus/pci/devices/<gpu_id>` já expõe todos os atributos lidos. Mas a escolha da implementação não é só por SO: depois de validar o SO, é preciso ler o fabricante PCI (`vendor`) e escolher AMD, NVIDIA ou Intel antes de instanciar.

## What Changes

- Os provedores de plataforma passam a implementar `TelemetryProvider` diretamente, com `telemetry_type` e `acquire()`: `LinuxCpuProvider`, `LinuxMemoryProvider`, `LinuxNetworkProvider` e `AmdLinuxGpuDevice`.
- `CpuMonitor`, `MemoryMonitor`, `NetMonitor` e `GpuMonitor` deixam de implementar o contrato e viram factories por SO: `build_cpu_provider()`, `build_memory_provider()`, `build_network_provider()` e `build_gpu_provider()`.
- `BaseCpuProvider`, `BaseMemoryProvider`, `BaseNetProvider` e o método `read()` são removidos; `acquire()` é a única leitura.
- `NullTelemetryProvider(telemetry_type)` centraliza o fallback de zeros para SO sem implementação, GPU ausente e `gpu_id` vazio.
- **GPU por PCI ID fixo, sem descoberta**: `GpuDeviceFinder`, `AmdLinuxGpuDeviceFinder`, `find_gpus()`, a consulta a `lspci` e o nome amigável são removidos. A factory fica em `gpu/factory.py` e resolve SO → vendor → implementação.
- **Tipo `gpu` genérico**: `amd_gpu` passa a ser `gpu` em `SUPPORTED_MONITOR_TYPES`, no registry e no default; a factory lê `vendor` (`0x1002` AMD, `0x10de` NVIDIA, `0x8086` Intel) e instancia a implementação disponível. Fabricante sem implementação falha com `ValueError`.
- `FrameMonitor` vira `FrameProvider` e `VulkanFrameMonitor` vira `VulkanFrameProvider`; o frame continua sem factory por ser uma única fonte de eventos.
- **BREAKING (config)**: `type: net` passa a `network` e `type: amd_gpu` passa a `gpu`. Os ids padrão `net` e `gpu` continuam, preservando layouts e chaves de payload.
- **BREAKING (interno)**: remoção dos wrappers, de `read()` e da descoberta de GPU; renomeação de módulo, classes, factories e vocabulário de coleção. Sem mudança de protocolo ou payload.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `daemon-config`: os monitores padrão passam a `net` (`type: network`) e `gpu` (`type: gpu`); `net` e `amd_gpu` deixam de ser tipos aceitos.
- `telemetry-collection`: rede vira `network`; frames deixam de citar classe interna; GPU passa a resolver PCI ID fixo, escolher o fabricante antes de instanciar, publicar zeros para `gpu_id` vazio e falhar para id ou fabricante inválido.

## Impact

- `service/hardware_monitor/base.py`: `NullTelemetryProvider`; contrato `TelemetryProvider` inalterado.
- `service/hardware_monitor/cpu/core.py` e `cpu/linux.py`: `LinuxCpuProvider` direto e `build_cpu_provider()`.
- `service/hardware_monitor/memory/core.py` e `memory/linux.py`: `LinuxMemoryProvider` direto e `build_memory_provider()`.
- `service/hardware_monitor/net/` → `network/`: `LinuxNetworkProvider`, `build_network_provider()` e `NetworkTelemetry`.
- `service/hardware_monitor/gpu/core.py`, `gpu/factory.py` e `gpu/linux_amd.py`: `GpuDevice` implementa o contrato, a factory resolve SO/vendor e `AmdLinuxGpuDevice` lê o dispositivo PCI; finder e `lspci` removidos.
- `service/hardware_monitor/frame/core.py` e `frame/vulkan_layer.py`: `FrameProvider`/`VulkanFrameProvider`.
- `service/hardware_monitor/hardware_monitor.py`: `ComponentRegistry`, `components`, builder `gpu` chamando a factory.
- `service/hardware_monitor/slots.py` → `component_monitor.py`: módulo e logger.
- `service/config/models.py`: `"network"` e `"gpu"` em `SUPPORTED_MONITOR_TYPES`, defaults `net`/`gpu`, validação de `interfaces`.
- Testes de provedores, configuração, payload contract, slots e Vulkan.
- `docs/service-architecture.md`.
- Sem mudanças em `layouts/`, `scripts/`, firmware, protocolo serial ou chaves de payload `net`/`gpu`.

## Out of Scope

- Renomear os ids padrão `net` e `gpu`; eles são o vínculo com layouts e com as chaves do payload.
- Alterar layouts, scripts de preview ou payloads de exemplo.
- Manter alias ou migração automática para `type: net`/`type: amd_gpu`; o corte é seco.
- Manter descoberta de GPU, auto-seleção de GPU única ou validação de múltiplas GPUs.
- Implementar NVIDIA ou Intel agora; a factory e o mapa de vendors ficam prontos, mas só AMD tem implementação.
- Renomear `ComponentMonitor`, `ComponentPolicy`, `HardwareMonitor` ou `GpuDevice`.
- Renomear `NetworkTelemetry` para `NetTelemetry`.
- Criar factory para o frame, que tem uma única implementação de evento.
