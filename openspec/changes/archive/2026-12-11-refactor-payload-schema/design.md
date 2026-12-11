# Design

## Context

Ver `proposal.md` - Why. Estado atual relevante:

- Cada provedor tem uma dataclass (`CpuTelemetry`, `MemoryTelemetry`, `GpuTelemetry`, `NetworkTelemetry`, `FrameTelemetry`) em unidades cruas, mas `acquire()` monta o dicionário canônico manualmente e `zero_payload()` repete as chaves.
- `ComponentMonitor` publica `dict` e o `SerialDevice` serializa esse mesmo `dict` em MessagePack; qualquer mudança de chave quebraria firmware e layouts.
- Monitores públicos (`CpuMonitor`, `MemoryMonitor`, `GpuMonitor`, `NetMonitor`) expõem um `get_telemetry()` que só repassa para o delegate de plataforma.
- Constraints: Python 3.10+, sem novas dependências, alvo Linux, protocolo serial e firmware intocados.

## Goals / Non-Goals

**Goals:**

- Uma única descrição de payload por tipo de monitor: a dataclass canônica.
- Zero derivado do mesmo schema, sem `zero_payload()` por provedor.
- `acquire()` devolve domínio tipado; dicionário existe apenas na fronteira do slot e no fio.
- Remover repasses `get_telemetry()` dos monitores públicos sem alterar o comportamento de expiração.

**Non-Goals:**

- Validação de tipos em runtime ou dependência de Pydantic.
- Alterar chaves, unidades ou ordem do payload no fio.
- Suportar provedores cuja amostra não seja 1:1 com a dataclass canônica.
- Renomear `ComponentMonitor.get_telemetry()` ou `HardwareMonitor.get_telemetry()`.

## Decisions

### D1. Dataclass canônica: nomes e unidades do payload

As cinco dataclasses passam a declarar exatamente as chaves do payload, com a unidade do fio:

| Dataclass | Campos |
|---|---|
| `CpuTelemetry` | `use: int` (%), `clock: int` (MHz), `temp: int` (°C) |
| `MemoryTelemetry` | `use: int` (MB), `swap: int` (MB) |
| `GpuTelemetry` | `use`, `clock`, `temp`, `vram_use: int` (MB), `vram_shared: int` (MB) |
| `NetworkTelemetry` | `down: int` (KB/s), `up: int` (KB/s) |
| `FrameTelemetry` | `fps_app`, `fps_app_min`, `ft_app`, `fps_out`, `fps_out_min`, `ft_out`, `fg_active` (inalterada) |

Conversões de unidade migram para a leitura de plataforma (`Linux*Provider`, `AmdLinuxGpuDevice`), onde os bytes existem. O arredondamento de `ft_app`/`ft_out` (duas casas) migra para a construção de `FrameTelemetry`.

**Alternativas:** manter unidades cruas e uma tabela estática de mapeamento (mais uma declaração, mesmo número de linhas); `TypedDict` (só ajuda com checker estático, que o projeto não roda); Pydantic (validação real, mas dependência e custo por amostra). A dataclass canônica é a menor mudança que elimina a duplicação.

### D2. Serialização no slot com `asdict` e zero derivado

No `ComponentMonitor`:

```python
self._zero = asdict(provider.telemetry_type())
...
data = asdict(sample)
```

`asdict()` é stdlib e percorre a dataclass, então a base não precisa de serializador nem de `zero_payload()`. O zero sai de `telemetry_type()` sem amostra, porque os defaults já são zero/`False`/`0.0`; o slot calcula esse zero uma vez no `__init__` e o reutiliza na expiração. `asdict()` também lida com campos aninhados, se um tipo futuro precisar.

**Alternativas:** laço manual com `fields()` (mesmo resultado, helper próprio); `to_payload()` por provedor (mantém cinco mapeamentos e o risco de drift); derivar o zero da primeira amostra (impossível antes dela e sem validação).

### D3. `acquire()` devolve dataclass tipada

`acquire() -> Optional[T]`. Para polling, nunca `None`; para `vulkan_frame`, `None` significa timeout UDP e não atualiza `last_ok`. O slot converte com `asdict(sample)` antes de publicar sob `Lock`. O snapshot continua sendo `dict`, então `HardwareMonitor` e `SerialDevice` não mudam.

**Alternativa:** `acquire()` continuar devolvendo `dict` e apenas o slot derivar o zero. Resolveria o drift, mas manteria o formato de fio dentro dos provedores e a conversão em `acquire()`.

### D4. Remover repasses e renomear leituras de plataforma

- `MemoryMonitor.get_telemetry()`, `CpuMonitor.get_telemetry()`, `GpuMonitor.get_telemetry()` e `NetMonitor.get_telemetry()` são removidos; `acquire()` chama `self._delegate.read()` (ou `self._selected_gpu.read()`), devolvendo `telemetry_type()` quando não há delegate/GPU.
- `Base*Provider.get_telemetry()` e `GpuDevice.get_telemetry()` são renomeados para `read()`.
- `FrameMonitor` mantém `receive_telemetry()` como seam da fonte de eventos e passa a implementar `acquire()` concretamente (`return self.receive_telemetry()`); `VulkanFrameMonitor` perde `acquire()` e `zero_payload()`.

**Rationale:** cada nível tem um papel — contrato público (`acquire`), leitura de plataforma (`read`), fonte de eventos (`receive_telemetry`). Sem método que só repassa, não há duplicação a manter sincronizada.

### D5. Validação estrutural sem nova dependência

- `__init_subclass__` valida, no import, que um `telemetry_type` declarado é dataclass.
- `asdict()` percorre a dataclass, então chave e tipo não podem divergir entre amostra e zero.
- Teste de contrato por tipo de monitor verifica que o conjunto de chaves é o esperado e que o zero tem os mesmos tipos da amostra.

Validação de tipo em runtime continua fora de escopo; o teste de contrato é o gate.

### D6. Fronteira de dicionário preservada

`ComponentMonitor._latest_data`, `_zero`, `HardwareMonitor.get_telemetry()` e o payload serial continuam `dict`. Isso mantém MessagePack, firmware e layouts intactos e isola a conversão em um ponto (slot).

## Risks / Trade-offs

- **Domínio passa a falar unidade de fio** (perde `ram_bytes`, `rx_bytes_per_sec`) → documentar a unidade em cada campo e cobrir os valores canônicos nos testes existentes.
- **Perda de precisão crua** (bytes → MB, bytes/s → KB/s) → nenhum consumidor usa os valores crus hoje; se surgir, um novo campo pode ser adicionado sem mudar o payload.
- **Churn mecânico em testes** que acessam campos crus ou comparam `acquire()` com dict → atualizar para `read()`, campos canônicos e `asdict(acquire())`; o teste de contrato evita regressão de schema.
- **Provedor futuro com payload não 1:1** → não há gancho de serialização por tipo; se necessário, o slot precisará de um caso específico, o que deve ser evitado até existir demanda real.
- **Custo de conversão por amostra** → o mesmo `dict` já era criado em `acquire()`; o zero agora é cacheado e deixa de ser reconstruído.
- **Nome `read()` colide com hábitos de `get_telemetry`** → renomeação mecânica e restrita à camada de plataforma; o contrato público continua `acquire()`.

## Migration Plan

Cutover atômico, sem migração de dados ou protocolo:

1. Base: `telemetry_type` e validação no import; sem serializador nem `zero_payload()`.
2. Slot: consumir dataclass, serializar via `asdict()` e cachear `_zero`.
3. Provedores de polling: canonicizar dataclasses, mover conversões para `read()` e remover repasses.
4. Frame: `acquire()` concreto na `FrameMonitor`, arredondamento na construção, remover `zero_payload()`.
5. Testes e `__init__.py` (somente se algum símbolo exportado mudar).
6. Verificar com `make daemon-tests` e `openspec validate refactor-payload-schema`.

Rollback: reverter o commit; não há estado persistido nem mudança de fio.

## Open Questions

Nenhuma pendente que altere specs, abordagem ou tarefas.
