# Tasks

## 1. Contrato e fallback

- [x] 1.1 Adicionar `NullTelemetryProvider(TelemetryProvider)` em `service/hardware_monitor/base.py`, recebendo `telemetry_type` no construtor e devolvendo `telemetry_type()` em `acquire()`; exportar em `service/hardware_monitor/__init__.py`. Verificação: `cd service && python3 -m py_compile hardware_monitor/base.py hardware_monitor/__init__.py`.
- [x] 1.2 Cobrir o fallback em `service/tests/test_payload_contract.py` com um caso de `NullTelemetryProvider` que devolve o zero da dataclass e preserva o schema. Verificação: `poetry -C service run pytest tests/test_payload_contract.py -q`.

## 2. CPU: provider direto e factory

- [x] 2.1 Em `service/hardware_monitor/cpu/core.py`, remover `BaseCpuProvider` e `CpuMonitor` e criar `build_cpu_provider(socket_id=0) -> TelemetryProvider`, com import lazy de `LinuxCpuProvider` e fallback `NullTelemetryProvider(CpuTelemetry)`. Em `cpu/linux.py`, fazer `LinuxCpuProvider(TelemetryProvider)` declarar `telemetry_type = CpuTelemetry` e implementar `acquire()` com a coleta atual; remover `read()`. Verificação: `cd service && python3 -m py_compile hardware_monitor/cpu/core.py hardware_monitor/cpu/linux.py`.
- [x] 2.2 Atualizar o builder `_build_cpu` para `build_cpu_provider` e migrar `test_hardware_telemetry.py` e `test_payload_contract.py` de `CpuMonitor`/`read()` para factory/provider com `acquire()`. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "cpu"` e `poetry -C service run pytest tests/test_payload_contract.py -q`.

## 3. Memória: provider direto e factory

- [x] 3.1 Em `service/hardware_monitor/memory/core.py`, remover `BaseMemoryProvider` e `MemoryMonitor` e criar `build_memory_provider() -> TelemetryProvider`. Em `memory/linux.py`, fazer `LinuxMemoryProvider(TelemetryProvider)` declarar `telemetry_type = MemoryTelemetry` e implementar `acquire()` com a conversão para MB; remover `read()`. Verificação: `cd service && python3 -m py_compile hardware_monitor/memory/core.py hardware_monitor/memory/linux.py`.
- [x] 3.2 Atualizar o builder `_build_memory` e migrar `test_hardware_telemetry.py` e `test_payload_contract.py` de `MemoryMonitor`/`read()` para factory/provider com `acquire()`. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "memory"` e `poetry -C service run pytest tests/test_payload_contract.py -q`.

## 4. Rede: provider direto, factory e tipo `network`

- [x] 4.1 Mover `service/hardware_monitor/net/` para `network/` com `git mv`; remover `BaseNetProvider` e `NetMonitor`; fazer `LinuxNetworkProvider(TelemetryProvider)` com `telemetry_type = NetworkTelemetry`, `acquire()` e sem `read()`; criar `build_network_provider(interfaces) -> TelemetryProvider`; atualizar builder `_build_network`, imports e `test_network_monitor.py` (incluindo loggers `hardware_monitor.network.*`). Verificação: `poetry -C service run pytest tests/test_network_monitor.py -q`.
- [x] 4.2 Em `service/config/models.py`, trocar `"net"` por `"network"` em `SUPPORTED_MONITOR_TYPES` e na validação de `interfaces`, mantendo `default_monitors["net"]["type"] == "network"`; atualizar `test_config.py`. Verificação: `poetry -C service run pytest tests/test_config.py -q`.
- [x] 4.3 Atualizar `test_payload_contract.py` para `LinuxNetworkProvider`/`NetworkTelemetry`. Verificação: `poetry -C service run pytest tests/test_payload_contract.py tests/test_network_monitor.py -q`.

## 5. GPU: factory OS → vendor e tipo `gpu`

- [x] 5.1 Em `service/hardware_monitor/gpu/core.py`, fazer `GpuDevice` herdar `TelemetryProvider`, declarar `telemetry_type = GpuTelemetry` e exigir `acquire()`; remover `GpuMonitor`, `GpuDeviceFinder` e o nome amigável. Criar `service/hardware_monitor/gpu/factory.py` com `build_gpu_provider(gpu_id)`: SO não-Linux ou `gpu_id` vazio → `NullTelemetryProvider(GpuTelemetry)` (vazio com `WARNING`); formato PCI inválido, caminho inexistente ou vendor sem implementação → `ValueError`; `vendor == 0x1002` → `AmdLinuxGpuDevice`. Em `gpu/linux_amd.py`, remover `AmdLinuxGpuDeviceFinder`, `find_gpus()` e `_get_gpu_friendly_name()`/`lspci`; `AmdLinuxGpuDevice` resolve `/sys/bus/pci/devices/<gpu_id>` (com `device_dir`/`hwmon_dir` opcionais para testes) e implementa `acquire()`, sem `read()` e sem `name`. Verificação: `cd service && python3 -m py_compile hardware_monitor/gpu/core.py hardware_monitor/gpu/factory.py hardware_monitor/gpu/linux_amd.py`.
- [x] 5.2 Em `service/config/models.py`, trocar `amd_gpu` por `gpu` em `SUPPORTED_MONITOR_TYPES` e manter `default_monitors["gpu"]["type"] == "gpu"`; renomear o builder `_build_amd_gpu` para `_build_gpu` e a chave do registry para `"gpu"`; atualizar `test_config.py` e `test_monitor_slots.py` onde o tipo aparece. Verificação: `poetry -C service run pytest tests/test_config.py -q`.
- [x] 5.3 Migrar `test_hardware_telemetry.py`/`test_payload_contract.py` de `GpuMonitor`/`read()`/finder para `build_gpu_provider`/`acquire()`; remover o teste de `lspci`, manter VRAM/GTT com `device_dir` temporário e cobrir: vendor AMD instancia o provider, vendor desconhecido (`0x10de`) levanta `ValueError`, `gpu_id` vazio devolve zeros com `WARNING`, id inválido levanta `ValueError`. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "gpu"` e `poetry -C service run pytest tests/test_payload_contract.py -q`.

## 6. Frame: nomes curtos e provider de evento

- [x] 6.1 Renomear `FrameMonitor` para `FrameProvider` e `VulkanFrameMonitor` para `VulkanFrameProvider`; manter `receive_telemetry()` como seam e `acquire()` concreto; atualizar imports, builder `_build_vulkan_frame` e `test_vulkan_layer.py`. Verificação: `poetry -C service run pytest tests/test_vulkan_layer.py -q`.

## 7. Coleção e módulo do ComponentMonitor

- [x] 7.1 Mover `service/hardware_monitor/slots.py` para `component_monitor.py` e `service/tests/test_monitor_slots.py` para `test_component_monitor.py` com `git mv`; atualizar imports em `__init__.py`, `hardware_monitor.py`, `test_payload_contract.py`, `test_vulkan_layer.py` e os filtros de logger para `hardware_monitor.component_monitor`. Verificação: `poetry -C service run pytest tests/test_component_monitor.py -q`.
- [x] 7.2 Renomear `MonitorRegistry` para `ComponentRegistry`, `create_slot()` para `create_component()`, `HardwareMonitor.slots`/`_build_slots()` para `components`/`_build_components()` e o parâmetro `slots=` para `components=`; atualizar `test_component_monitor.py` e `test_vulkan_layer.py`. Verificação: `poetry -C service run pytest tests/test_component_monitor.py tests/test_vulkan_layer.py -q`.

## 8. Documentação

- [x] 8.1 Atualizar `docs/service-architecture.md` com factories, providers diretos, `NullTelemetryProvider`, `component_monitor`, GPU por PCI ID fixo e nomes curtos, mantendo `net` na lista de ids e nas chaves de layout. Verificação: `rg -n "CpuMonitor|MemoryMonitor|NetMonitor|GpuMonitor|FrameMonitor|VulkanFrameMonitor|BaseCpuProvider|BaseMemoryProvider|BaseNetProvider|GpuDeviceFinder|slots.py" docs/service-architecture.md` sem resultados.

## 9. Integração e verificação final

- [x] 9.1 Confirmar que wrappers, readers, `read()`, descoberta de GPU e o tipo antigo `amd_gpu` não sobraram. Verificação: `rg -n "class (CpuMonitor|MemoryMonitor|NetMonitor|GpuMonitor|FrameMonitor|VulkanFrameMonitor)|class Base(Cpu|Memory|Net)Provider|class .*GpuDeviceFinder|def find_gpus|def read\(|lspci|amd_gpu|MonitorRegistry|create_slot|hardware_monitor\.slots" service/hardware_monitor docs --glob '!**/__pycache__/**'` sem resultados.
- [x] 9.2 Confirmar que layouts, scripts e a chave de payload `net` não mudaram. Verificação: `git diff --name-only -- layouts scripts` vazio e `rg -n "net\\.down|net\\.up" layouts` ainda presente.
- [x] 9.3 Executar a suíte Python completa. Verificação: `make daemon-tests` termina com todos os testes verdes.
- [x] 9.4 Validar a mudança OpenSpec. Verificação: `openspec validate normalize-telemetry-naming --strict` sem issues.

## Workflow follow-up

- Arquivar a mudança após revisão e testes verdes.
- Documentar que `type: net` agora é `type: network` e que o id pode continuar `net`.
