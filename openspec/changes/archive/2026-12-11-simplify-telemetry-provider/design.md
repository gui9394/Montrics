# Design

## Context

Ver `proposal.md` — Why. Estado atual: `base.py` declara `TelemetryProvider(ABC)` com `telemetry_type: type`, `acquire()` abstrato, validação em `__init_subclass__` e a classe `NullTelemetryProvider`; `ComponentMonitor.__init__` faz `asdict(provider.telemetry_type())`; os builders de CPU/RAM/rede/GPU devolvem nulo em silêncio fora do Linux e `gpu/factory.py` levanta `ValueError` para PCI inválido e vendor desconhecido, o que derruba o `daemon.py` (sem `try` no `main`).

## Goals / Non-Goals

**Goals**

- Contrato mínimo: `open()`, `read()`, `close()`, `schema()`, com a dataclass injetada no construtor.
- Base instanciável como provedor nulo, eliminando uma classe pública e a validação de subclasse.
- Construção resiliente por monitor, com log acionável e `_status: false` na tela.

**Non-Goals**

- Recuperação em runtime (re-tentar abrir device após falha de construção).
- Recarregar configuração sem reiniciar.
- Unificar o schema com o `_status` (continuam canais separados).

## Decisions

### D1 — Dataclass no construtor, base concreta, `NullTelemetryProvider` removida

```python
class TelemetryProvider:
    def __init__(self, telemetry_type: type) -> None:
        if not (isinstance(telemetry_type, type) and is_dataclass(telemetry_type)):
            raise TypeError(...)
        self._telemetry_type = telemetry_type

    def schema(self) -> Dict[str, Any]:
        return asdict(self._telemetry_type())
```

Alternativa descartada: manter `read()` abstrato e uma `NullProvider` mínima. O custo de removê-la é perder a detecção estática de um `read()` esquecido; a mitigação é um teste que constrói cada provedor concreto e verifica que `read` está sobrescrito e que `schema()` casa com o schema canônico. A base sem métodos abstratos também dispensa `ABC`/`abstractmethod` e `__init_subclass__` (a validação vira `TypeError` na construção, ponto único).

Consequência aceita: `TelemetryProvider(<Dataclass>)` é o nulo e **nunca publica amostra**; com `_has_sample` falso, o monitor reporta `_status: false` para sempre (antes, `NullTelemetryProvider.acquire()` devolvia o dataclass zerado e contava como amostra válida). Layouts sem `condition: "_status..."` continuam exibindo zeros; com condições, o bloco fica oculto — que é o comportamento desejado para "sem hardware/fonte".

### D2 — `schema()` no consumidor

`ComponentMonitor.__init__` troca `asdict(provider.telemetry_type())` por `provider.schema()`; `asdict` continua no consumidor apenas para amostras (`asdict(sample)`). Efeito colateral: o consumidor deixa de conhecer a dataclass, e qualquer provider — inclusive o nulo — entrega o mesmo contrato.

### D3 — `acquire()` → `read()`

Renomeação mecânica. `FrameProvider.read()` mantém a delegação de uma linha para `receive_telemetry()`, que segue `@abstractmethod`. `_loop` do `ComponentMonitor` chama `provider.read()`. `None` continua significando "sem amostra nesta tentativa" e não atualiza `last_ok`.

### D4 — Degradação no builder, com log por monitor

O builder é quem conhece o motivo (SO, vendor, path PCI) e o tipo de telemetria; o agregador não. Por isso a degradação vive nos builders, e `HardwareMonitor._build_components` continua apenas como backstop de exceção inesperada.

| Situação | Nível | Resultado |
|---|---|---|
| SO não-Linux (cpu/mem/net/gpu) | `WARNING` | `TelemetryProvider(<T>)` |
| `gpu_id` vazio | `WARNING` (existente) | `TelemetryProvider(GpuTelemetry)` |
| `gpu_id` malformado / PCI inexistente | `ERROR` | `TelemetryProvider(GpuTelemetry)` |
| Vendor sem implementação | `WARNING` | `TelemetryProvider(GpuTelemetry)` |
| Exceção inesperada no builder | `ERROR` + `exc_info` | re-raise (é bug) |

Builders ganham `monitor_id: str = ""` opcional, repassado pelos closures de `hardware_monitor.py`; a mensagem inclui id, motivo e o efeito (`_status=false`). Sem o id, dois monitores do mesmo tipo gerariam linhas indistinguíveis.

### D5 — Nível de log separa ambiente de configuração

`WARNING` = ambiente sem suporte (SO, vendor) ou campo opcional vazio; `ERROR` = configuração inválida (`gpu_id` que não existe). Assim `journalctl` distingue "esta máquina não tem suporte" de "você digitou errado" sem precisar de níveis novos.

## Risks / Trade-offs

- **`read()` esquecido vira monitor eternamente indisponível e silencioso** → teste que verifica `type(p).read is not TelemetryProvider.read` para cada provedor concreto, além do `_status:false` visível.
- **Base instanciável convida a usar `TelemetryProvider(X)` como provedor real** → docstring da classe declara que a instância direta é o provedor nulo.
- **Ruído no macOS** (3 `WARNING`s por execução de dev) → aceito; é a informação que falta hoje.
- **Testes que inspecionam `provider_cls.telemetry_type` sem construir** → passam a construir instâncias; GPU exige `device_dir`/`hwmon_dir` de tmp, como os testes atuais já fazem.
- **`FrameProvider` e `LinuxMemoryProvider` ganham `__init__` só para injetar a dataclass** → custo de 2 linhas cada, aceito em troca de um construtor único de schema.
- **`schema()` copia via `asdict`** → chamado uma vez por monitor na construção, sem custo no loop.

## Migration Plan

1. Contrato e provedores (base, provedores concretos, `FrameProvider`).
2. Builders com degradação e logs.
3. Consumidor (`ComponentMonitor`) e exports do pacote.
4. Documentação (`docs/service-architecture.md`).
5. Rollback: reverter o commit; não há estado persistido nem migração de dados.

## Open Questions

Nenhuma pendente que altere contrato, abordagem ou tarefas.
