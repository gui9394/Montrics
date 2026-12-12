# Tasks

## 1. Contrato da base e provedores

- [x] 1.1 Reescrever `service/hardware_monitor/base.py`: `__init__(telemetry_type)` com validação de dataclass, `schema()` devolvendo `asdict(self._telemetry_type())`, `read()` com retorno padrão `None`, remover `ABC`/`abstractmethod`/`__init_subclass__` e a classe `NullTelemetryProvider` — verificar com `poetry -C service run python -c "from hardware_monitor.base import TelemetryProvider; from hardware_monitor.cpu.core import CpuTelemetry; assert TelemetryProvider(CpuTelemetry).schema() == {'use': 0, 'clock': 0, 'temp': 0}"` no devcontainer
- [x] 1.2 Injetar a dataclass via `super().__init__(...)` nos provedores concretos (`cpu/linux.py`, `memory/linux.py`, `network/linux.py`, `gpu/core.py` + `gpu/linux_amd.py`, `frame/core.py` + `frame/vulkan_layer.py`) e trocar `acquire` por `read` — verificar com `poetry -C service run python -c "from hardware_monitor.memory.linux import LinuxMemoryProvider; assert LinuxMemoryProvider().schema() == {'use': 0, 'swap': 0}"`
- [x] 1.3 Atualizar `service/hardware_monitor/__init__.py` (remover `NullTelemetryProvider` do import e do `__all__`) — verificar com `poetry -C service run python -c "import hardware_monitor as hm; assert 'NullTelemetryProvider' not in hm.__all__"`
- [x] 1.4 Atualizar testes de contrato: em `tests/test_payload_contract.py` o caso do nulo vira teste de `schema()`, o teste de schema canônico passa a **construir** cada provedor (GPU com `device_dir`/`hwmon_dir` temporários) e o caso de dataclass inválida vira erro na construção; trocar `acquire` por `read` nos fakes de `test_component_monitor.py`, `test_serial_device.py` e `test_hardware_telemetry.py` — verificar com `pytest tests/test_payload_contract.py tests/test_hardware_telemetry.py -q`
- [x] 1.5 Adicionar teste que garante que cada provedor concreto sobrescreve `read` (`type(p).read is not TelemetryProvider.read`) — verificar com `pytest tests/test_payload_contract.py -q`

## 2. Degradação e log na construção

- [x] 2.1 Adicionar `monitor_id: str = ""` aos builders `build_cpu_provider`, `build_memory_provider`, `build_network_provider`, `build_gpu_provider` e repassar o id nos closures de `hardware_monitor.py` — verificar com `pytest tests/test_hardware_telemetry.py -q` e inspeção de uma mensagem de log contendo o id
- [x] 2.2 Degradar CPU/RAM/rede em SO não-Linux com `WARNING` (id + plataforma) e provedor nulo, em vez de retorno silencioso — verificar com teste usando `monkeypatch.setattr(sys, "platform", "darwin")` e `caplog`, assertando `WARNING` por monitor e `schema()` zerado
- [x] 2.3 Degradar a factory de GPU: SO não-Linux `WARNING`, `gpu_id` malformado/PCI inexistente `ERROR`, vendor desconhecido `WARNING`, todos com id e provedor nulo — verificar com testes de `caplog` em `tests/test_hardware_telemetry.py` usando `sysfs_root` temporário para os casos de PCI/vendor
- [x] 2.4 Manter exceção inesperada como falha: log `ERROR` com `exc_info` e re-raise — verificar com teste que injeta builder que levanta e espera a propagação com registro de erro

## 3. Consumidor

- [x] 3.1 Trocar `asdict(provider.telemetry_type())` por `provider.schema()` e `provider.acquire()` por `provider.read()` em `service/hardware_monitor/component_monitor.py` — verificar com `pytest tests/test_component_monitor.py -q`
- [x] 3.2 Cobrir o comportamento novo do provedor nulo: monitor sem amostra reporta indisponível (`_status: false`) desde a construção — verificar com caso em `tests/test_component_monitor.py` usando `TelemetryProvider(CpuTelemetry)` e `pytest tests/test_component_monitor.py -q`

## 4. Documentação

- [x] 4.1 Atualizar `docs/service-architecture.md`: contrato `open`/`read`/`close`/`schema`, diagrama sem `acquire()` e sem `NullTelemetryProvider`, nó de fallback nulo e tabela de níveis de log — verificar que `rg "acquire\(|NullTelemetryProvider" docs service --glob '!**/.venv/**'` não retorna nada

## 5. Verificação final

- [x] 5.1 Rodar a suíte completa (`poetry -C service run pytest -q`) e `pyright hardware_monitor config` no devcontainer — verificar saída verde e 0 errors
- [x] 5.2 Validar o change com `openspec validate simplify-telemetry-provider --strict` — verificar a saída do comando

## Workflow follow-up

- Arquivar o change depois de `telemetry-presence` e `rename-gpu-provider` estarem resolvidos, para evitar três diffs sobrepostos em `base.py`/`gpu/*`.
