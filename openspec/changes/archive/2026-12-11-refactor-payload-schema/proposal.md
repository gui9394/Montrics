# Proposal

## Why

Cada provedor descreve seu payload duas vezes — em `acquire()` e em `zero_payload()` — sem nenhuma checagem que mantenha as duas descrições alinhadas. Como os contratos são fixos e previsíveis, a segunda descrição é derivável: basta a dataclass de telemetria ser a fonte única de nomes, tipos e unidades. Isso remove a duplicação, elimina o risco de drift de chaves e impede que o formato de fio (dicionário) vaze para dentro dos providers.

## What Changes

- As dataclasses de telemetria passam a ser o contrato canônico: nomes de campos e unidades iguais às do payload (`use`, `clock`, `temp`, `swap`, `vram_use`, `vram_shared`, `down`, `up`).
- `TelemetryProvider.acquire()` passa a devolver a dataclass tipada (`Optional[T]`), não um dicionário; `None` continua reservado a fontes de evento sem amostra.
- A serialização dicionário é feita pelo `ComponentMonitor` com `dataclasses.asdict()`, a partir da amostra ou de `telemetry_type()` quando ainda não há amostra.
- `zero_payload()` é removido: o zero é `asdict(telemetry_type())`, calculado uma vez no `__init__` do slot e devolvido na expiração.
- Os métodos `get_telemetry()` de repasse nos monitores públicos (`MemoryMonitor`, `CpuMonitor`, `GpuMonitor`, `NetMonitor`) são removidos; `acquire()` chama diretamente a leitura de plataforma, renomeada para `read()`.
- `FrameMonitor` mantém `receive_telemetry()` como leitura da fonte de eventos e implementa `acquire()` uma única vez na base do frame; `ft_app`/`ft_out` passam a ser arredondados na construção de `FrameTelemetry`.
- **BREAKING (interno)**: assinatura de `acquire()`, remoção de `zero_payload()` e renomeação das leituras de plataforma para `read()`. O payload MessagePack, o firmware e os layouts não mudam.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `telemetry-collection`: o contrato de payload dos provedores passa a ser derivado de uma dataclass canônica, o payload zerado passa a derivar de `asdict(telemetry_type())` e `vulkan_frame.acquire()` passa a devolver `FrameTelemetry`.

## Impact

- `service/hardware_monitor/base.py`: contrato `TelemetryProvider` e validação de `telemetry_type` no import; sem serializador na base.
- `service/hardware_monitor/slots.py`: `ComponentMonitor` consome dataclass, serializa com `asdict()` e cacheia o zero.
- `service/hardware_monitor/{cpu,memory,gpu,net}/core.py`: remoção de `zero_payload()` e do repasse `get_telemetry()`; `acquire()` devolve a dataclass canônica.
- `service/hardware_monitor/{cpu,memory,gpu,net}/linux*.py`: conversão de unidades movida para a leitura de plataforma, renomeada para `read()`.
- `service/hardware_monitor/frame/core.py` e `frame/vulkan_layer.py`: `acquire()` concreto no frame, arredondamento na construção e remoção de `zero_payload()`.
- Testes de `service/tests/` que comparam `acquire()` com dicionário, chamam `zero_payload()` ou leem providers de plataforma.
- Sem mudanças em `firmware/`, `layouts/`, protocolo serial, Vulkan Layer ou scripts.

## Out of Scope

- Alterar chaves, unidades ou formato do payload no fio.
- Adicionar validação de tipos em runtime ou dependências como Pydantic.
- Renomear `ComponentMonitor.get_telemetry()` ou `HardwareMonitor.get_telemetry()`.
- Unificar os demais `get_telemetry` de delegates além da renomeação para `read()`.
- Suporte a fontes de telemetria que não sejam 1:1 com a dataclass canônica.
