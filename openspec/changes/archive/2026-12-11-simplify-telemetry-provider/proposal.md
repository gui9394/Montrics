# Proposal

## Why

Dois problemas no mesmo contrato. Primeiro, `TelemetryProvider` acumulou cerimônia: classe abstrata sem nenhum método abstrato útil além de `acquire`, validação em `__init_subclass__`, uma classe `NullTelemetryProvider` só para instanciar um dataclass, e um consumidor (`ComponentMonitor`) que precisa conhecer a dataclass para fabricar o payload zerado. Segundo, falhas de construção são hostis a um serviço de sistema: vendor sem implementação e `gpu_id` inválido derrubam o daemon inteiro com traceback, enquanto SO não-Linux cai em provedor nulo sem emitir nada — o operador vê o bloco ausente na tela e nenhuma linha no `journalctl`.

## What Changes

- `TelemetryProvider` passa a receber a dataclass no construtor (`__init__(telemetry_type)`), validá-la ali e expor `schema()` devolvendo o payload canônico zerado (`asdict`), de modo que o consumidor não toque na dataclass.
- `acquire()` é renomeado para `read()`, com implementação padrão que devolve `None`; a base deixa de ser abstrata e `NullTelemetryProvider` é removida — o provedor nulo passa a ser `TelemetryProvider(<Dataclass>)`.
- **BREAKING** (interno): `acquire()` sai do contrato e `NullTelemetryProvider` sai do `__all__`.
- Builders degradam em vez de matar o daemon: SO não-Linux e vendor sem implementação caem em provedor nulo com `WARNING`; `gpu_id` vazio mantém o `WARNING` atual; `gpu_id` malformado ou PCI inexistente cai em provedor nulo com `ERROR`; exceção inesperada continua propagando.
- Builders recebem `monitor_id` opcional para a mensagem de log identificar o monitor afetado.
- `ComponentMonitor` passa a usar `provider.schema()` e `provider.read()`; monitor com provedor nulo reporta `_status: false` continuamente.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `telemetry-collection`: ciclo de vida passa a consumir `read()`; as requirements de `gpu_id` inválido e de fabricante sem implementação deixam de exigir `ValueError` e passam a exigir degradação com log e provedor nulo; nova requirement normatiza o registro explícito de fallback na construção para SO e fabricante.

## Impact

- `service/hardware_monitor/base.py`, `component_monitor.py`, `hardware_monitor.py`, `__init__.py`.
- `service/hardware_monitor/{cpu,memory,network}/core.py`, `gpu/factory.py`, `frame/core.py` e os provedores concretos (`cpu/linux.py`, `memory/linux.py`, `network/linux.py`, `gpu/linux_amd.py`, `frame/vulkan_layer.py`).
- `service/tests/test_payload_contract.py`, `test_component_monitor.py`, `test_serial_device.py`, `test_hardware_telemetry.py`.
- `docs/service-architecture.md` (contrato, diagrama e menções a `acquire`/`NullTelemetryProvider`).
- Sem dependências novas; protocolo serial, schema zerado publicado e layouts permanecem inalterados.

## Fora de escopo

- Ausência por campo (métrica individual nula dentro de um monitor).
- Hot-reload de configuração ou reconstrução de componentes em execução.
- Validar vendor na carga da configuração (continua decisão de runtime via sysfs).
- Alterar o payload canônico zerado, o protocolo `data`/`_status` ou qualquer layout.
- Renomear `GpuDevice`/`GpuTelemetry` (tratado em `rename-gpu-provider`).
