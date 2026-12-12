# Design

## Context

Ver `proposal.md` — Why. Estado atual relevante: `ComponentMonitor.get_telemetry()` fabrica `asdict(telemetry_type())` na expiração, então ausência e amostra real são indistinguíveis no fio; o firmware já pula binds cujo caminho é nulo (`ui_binding_manager.cpp`, gate `val.isNull() → continue`), o que faz "chave ausente" congelar o widget em vez de indicar falta de dado. `_is_stale` existe mas só é marcado quando `log_expiry` está ativo. `RESERVED_MONITOR_IDS` já contém `"type"`, então o namespace de proteção do envelope existe.

## Goals / Non-Goals

**Goals**

- Presença monitor-level explícita, sem alterar o schema canônico zerado nem o enquadramento serial.
- Gap visual honesto em charts sem sintaxe nova no parser de expressões.
- Remover o parâmetro genérico `T` sem alterar comportamento observável.

**Non-Goals**

- Ausência por campo (métrica individual).
- Novo pacote, novo handshake ou novo operador de expressão.
- Escolher o artefato visual dos placeholders nesta change.

## Decisions

### D1 — Canal de presença: mapa booleano `_status` no topo do pacote `data`

`{"type": "data", "_status": {"cpu": true, "gpu": false}, "cpu": {...}, "gpu": {...}}`, sempre com todos os ids configurados.

Alternativas descartadas:

- **Omitir a chave do monitor**: exigiria predicado novo no parser do firmware (`?chave`) para o layout expressar ausência, porque o gate de nulo transforma omissão em congelamento, não em gap nem em placeholder. Reescreveria a requirement de estabilidade do schema zerado.
- **`null` no lugar do monitor**: mesmo custo do anterior.
- **Flag dentro do monitor** (`gpu._ok`): polui toda dataclass de telemetria e conflita com "mesmas chaves e tipos" do schema zerado.

`_status` mantém o payload canônico intacto e as condições usam operadores já existentes: `condition: "_status.gpu"` (visível quando disponível) e `condition: "_status.gpu <= 0"` (placeholder). A comparação numérica de booleano já é suportada (`UI_EvaluateBool` converte `bool` em `0/1`).

### D2 — Detecção no `ComponentMonitor`, composição no `HardwareMonitor`, montagem no `SerialDevice`

- `ComponentMonitor.get_snapshot() -> tuple[dict, bool]` decide disponibilidade sob o mesmo `Lock` e a mesma checagem `monotonic()` que já decide o zeramento, com um flag `_has_sample` marcado na primeira amostra aceita para que o estado inicial (antes de qualquer coleta) também conte como indisponível; `get_telemetry()` passa a delegar (`get_snapshot()[0]`), preservando chamadores e testes.
- `_is_stale` passa a ser marcado na expiração **independentemente** de `log_expiry`; o `WARNING`/`INFO` continua condicionado a `log_expiry`, preservando a política de monitores de eventos silenciosos.
- `HardwareMonitor.snapshot() -> tuple[dict[str, dict], dict[str, bool]]`; `get_telemetry()` delega à primeira parte para compatibilidade.
- `SerialDevice` compõe o pacote: monitores + `type` + `_status`.

Rationale: um único relógio por componente evita divergência entre "payload zerado" e "flag de disponibilidade" — ambos saem da mesma leitura. Calcular staleness no agregador exigiria duplicar a política de expiração.

### D3 — Gap de chart decidido no ponto de escrita, não na visibilidade

No ramo de chart de `UIBinding_ApplyData`, antes de avaliar o valor: extrair o primeiro segmento de `expr.key` (`gpu.use` → `gpu`) e, se `doc["_status"][segmento]` for booleano `false`, chamar `lv_chart_set_next_value(..., LV_CHART_POINT_NONE)` e pular a atualização daquele bind. Não atualizar `raw_history` nesse slot — a autoescala e a renormalização já ignoram `NONE` (`ui_binding_manager.cpp`, checagem `y_arr[k] != LV_CHART_POINT_NONE`).

Alternativa descartada: `condition` na série. Ela só chama `lv_chart_hide_series`; o loop de valores continua empurrando `0`, então o histórico enche de zeros escondidos e a série volta com vale falso na recuperação.

Compatibilidade: se `_status` não existir no documento (daemon antigo), tratar como disponível — nenhum gap, comportamento atual preservado. O gate `val.isNull() → continue` permanece, então layouts que já dependiam de congelamento não mudam.

Limitação aceita: expressão de série que some monitores distintos (`cpu.x + gpu.y`) usa só o primeiro segmento; fica documentado como padrão a não misturar monitores numa mesma série.

### D4 — Remover `T` de `TelemetryProvider`

`class TelemetryProvider(ABC)` com `telemetry_type: type` (atributo de instância, não `ClassVar`, porque `NullTelemetryProvider` precisa de tipo por instância) e `acquire() -> Optional[Any]`; `NullTelemetryProvider(TelemetryProvider)` guarda o tipo e devolve `self.telemetry_type()`. O `Optional` permanece: é o sinal de "sem amostra", agora consumido por `get_snapshot()`.

Alternativa descartada: manter `T` e propagá-lo (`ComponentMonitor[T]`, builders genéricos) — mais código e nenhum consumidor, já que o dado vira `asdict()`/`Any` antes de sair do monitor.

### D5 — `_status` como id reservado na configuração

Estender `RESERVED_MONITOR_IDS` com `"_status"` em `service/config/models.py`, reutilizando a validação existente que já rejeita `"type"`. O erro é `ValueError` na construção da configuração, antes de qualquer thread iniciar.

## Risks / Trade-offs

- **Layout sem `condition` mostra `0` durante a indisponibilidade** → padrão documentado em `docs/layout.md` e exemplificado nos layouts do repositório; sem lint automático nesta change.
- **Histórico de série oculta enchendo de zeros** → resolvido por D3, que escreve `NONE` no ponto de atualização e não depende de `condition`.
- **Firmware novo + daemon antigo** → `_status` ausente: condições sobre `_status` nunca avaliam (gate de nulo) e D3 trata como disponível; telas se comportam como hoje.
- **Daemon novo + firmware antigo** → chave extra no topo do pacote é ignorada: o dispatcher só lê `type` e os binds leem seus próprios caminhos.
- **Placeholder `_status.<id> <= 0` depende da conversão bool→`0/1`** → contrato verificado em `UI_EvaluateBool`; coberto por scenario do delta de `dynamic-layout-engine`.
- **`RESERVED_MONITOR_IDS` novo quebra config existente com id `_status`** → falha explícita e imediata, com mensagem citando o id reservado; o id era inutilizável como chave de dados de qualquer forma.

## Migration Plan

1. Daemon (schema aditivo, compatível com firmware atual).
2. Firmware (regra de gap e condições sobre `_status`).
3. Layouts e `docs/layout.md`.
4. `scripts/preview_layout.py` e `scripts/test_sender.py` passam a incluir `_status` para os previews refletirem as condições.

Rollback independente nos dois sentidos: remover `_status` do daemon ou reverter o firmware não invalida o outro lado.

## Open Questions

- Quais layouts recebem placeholders e com que artefato visual (texto `--`, ícone, cor) — decisão de produto, não muda contrato nem tasks.
