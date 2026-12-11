# Tasks

## 1. Contrato base e slot

- [x] 1.1 Reescrever `TelemetryProvider` em `service/hardware_monitor/base.py` com `telemetry_type` e validação de `telemetry_type` dataclass no `__init_subclass__`; sem serializador na base e sem `zero_payload()` abstrato. Verificação: `cd service && python3 -m py_compile hardware_monitor/base.py` e o teste de 1.2 exercita o zero do slot com dataclass fake.
- [x] 1.2 Atualizar `ComponentMonitor` em `service/hardware_monitor/slots.py` para consumir dataclass de `acquire()`, serializar com `asdict(sample)` e cachear `self._zero = asdict(provider.telemetry_type())`; atualizar os fakes de `service/tests/test_monitor_slots.py` para dataclasses com `telemetry_type`. Verificação: `poetry -C service run pytest tests/test_monitor_slots.py`.
- [x] 1.3 Atualizar `docs/service-architecture.md` para citar `asdict()` em vez de `zero_payload()` no diagrama e na tabela de componentes. Verificação: `rg -n "zero_payload" docs/service-architecture.md` sem resultados.

## 2. Provedor CPU

- [x] 2.1 Canonicalizar `CpuTelemetry` (`use`, `clock`, `temp`) e renomear `LinuxCpuProvider.get_telemetry()` para `read()`, mantendo as conversões de unidade na leitura; atualizar os testes de CPU. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "cpu"`.
- [x] 2.2 Em `CpuMonitor`, declarar `telemetry_type = CpuTelemetry`, remover `get_telemetry()` de repasse e `zero_payload()`, e fazer `acquire()` devolver `read()` ou `CpuTelemetry()`. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "cpu"`.

## 3. Provedor de memória

- [x] 3.1 Canonicalizar `MemoryTelemetry` (`use`, `swap` em MB) e renomear `LinuxMemoryProvider.get_telemetry()` para `read()`, convertendo bytes para MB na leitura; atualizar os testes de memória. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "memory"`.
- [x] 3.2 Em `MemoryMonitor`, declarar `telemetry_type`, remover o repasse `get_telemetry()` e `zero_payload()`, e fazer `acquire()` devolver `read()` ou `MemoryTelemetry()`. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "memory"`.

## 4. Provedor GPU

- [x] 4.1 Canonicalizar `GpuTelemetry` (`use`, `clock`, `temp`, `vram_use`, `vram_shared` em MB) e renomear `AmdLinuxGpuDevice.get_telemetry()` para `read()`, convertendo VRAM/GTT para MB na leitura; atualizar os testes de GPU. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "gpu"`.
- [x] 4.2 Em `GpuMonitor`, declarar `telemetry_type`, remover o repasse `get_telemetry()` e `zero_payload()`, e fazer `acquire()` devolver `selected_gpu.read()` ou `GpuTelemetry()`. Verificação: `poetry -C service run pytest tests/test_hardware_telemetry.py -q -k "gpu"`.

## 5. Provedor de rede

- [x] 5.1 Canonicalizar `NetworkTelemetry` (`down`, `up` em KB/s) e renomear `LinuxNetProvider.get_telemetry()` para `read()`, convertendo as taxas na leitura; atualizar `service/tests/test_net_monitor.py`. Verificação: `poetry -C service run pytest tests/test_net_monitor.py`.
- [x] 5.2 Em `NetMonitor`, declarar `telemetry_type`, remover o repasse `get_telemetry()` e `zero_payload()`, e fazer `acquire()` devolver `read()` ou `NetworkTelemetry()`. Verificação: `poetry -C service run pytest tests/test_net_monitor.py`.

## 6. Provedor de quadros

- [x] 6.1 Em `service/hardware_monitor/frame/core.py`, declarar `telemetry_type = FrameTelemetry` e implementar `acquire()` concreto que devolve `receive_telemetry()`. Em `frame/vulkan_layer.py`, remover `acquire()` e `zero_payload()` e arredondar `ft_app`/`ft_out` para duas casas na construção de `FrameTelemetry`. Verificação: `poetry -C service run pytest tests/test_vulkan_layer.py`.
- [x] 6.2 Atualizar `service/tests/test_vulkan_layer.py` para comparar o timeout com `asdict(FrameTelemetry())` e cobrir `ft_app`/`ft_out` arredondados. Verificação: `poetry -C service run pytest tests/test_vulkan_layer.py`.

## 7. Integração e verificação final

- [x] 7.1 Criar `service/tests/test_payload_contract.py` parametrizado sobre as cinco dataclasses: cada `telemetry_type` declarado pelos provedores públicos corresponde ao tipo esperado, e o zero do slot devolve exatamente as chaves canônicas com zero/`False`/`0.0` do tipo correto. Verificação: `poetry -C service run pytest tests/test_payload_contract.py`.
- [x] 7.2 Confirmar que `zero_payload` e os repasses `get_telemetry()` não sobraram na árvore de monitores. Verificação: `rg -n "zero_payload|def get_telemetry" service/hardware_monitor` retorna apenas `ComponentMonitor.get_telemetry()` e `HardwareMonitor.get_telemetry()`.
- [x] 7.3 Executar a suíte Python completa. Verificação: `make daemon-tests` termina com todos os testes verdes.
- [x] 7.4 Validar a mudança OpenSpec. Verificação: `openspec validate refactor-payload-schema` sem issues.

## Workflow follow-up

- Arquivar a mudança após a revisão e os testes verdes.
- Conferir que o payload MessagePack e o firmware permaneceram inalterados.
