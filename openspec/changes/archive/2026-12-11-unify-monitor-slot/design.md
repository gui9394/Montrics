# Design

## Context

Ver `proposal.md - Why`. Hoje `PollingSlot` e `ListenerSlot` repetem thread, `Lock`, snapshot, `_last_ok` e expiração; `TelemetryProvider.collect()` e `ListenerProvider.receive()` repetem a mesma ideia de aquisição com contratos diferentes. O consumidor é único (este repositório), então não há compatibilidade externa a preservar.

## Goals / Non-Goals

**Goals:**
- Um contrato de provedor e uma classe de slot concretos.
- Uma única máquina de estados (fresh → expirado → fresh) parametrizada por política.
- Preservar isolamento: uma thread daemon por instância de slot, single-flight por provedor.

**Non-Goals:**
- Pool/executor compartilhado de threads.
- Alterar payloads, protocolo UDP, `config.yml` ou a lógica interna de cada provedor.
- Manter aliases de compatibilidade (`PollingSlot`, `ListenerSlot`, `ListenerProvider`, `collect`, `receive`) — cutover limpo.

## Decisions

### 1. Contrato único `TelemetryProvider`
- **Decisão**: `open() -> None` e `close() -> None` concretos (no-op), `acquire() -> Optional[Dict[str, Any]]` e `zero_payload() -> Dict[str, Any]` abstratos.
- **Semântica**: `acquire()` pode bloquear (fonte de eventos) ou retornar imediatamente (polling); `None` significa "nenhuma amostra nesta tentativa" e **não** atualiza o frescor.
- **Racional**: elimina a bifurcação provedor/slot; `hasattr(provider, "start")` deixa de existir.

### 2. `ComponentMonitor` concreto + `ComponentPolicy`
- **Decisão**: `ComponentPolicy(acquire_pause, expiry_timeout, log_expiry)` como frozen dataclass; `ComponentMonitor(monitor_id, provider, policy)` como única implementação de slot.
- **Presets**: `ComponentMonitor.polling(id, provider, poll_interval, stale_timeout)` → `acquire_pause>0`, `log_expiry=True`; `ComponentMonitor.listening(id, provider, idle_timeout=2.0)` → `acquire_pause=0`, `log_expiry=False`.
- **Racional**: congela a intenção nos builders e evita que `log_expiry` seja configurado por engano; ainda há um único tipo.

### 3. Loop único
```
enquanto running:
    sample = provider.acquire()        # pode bloquear
    se exceção: break se parando; senão ERROR + backoff (max(acquire_pause, 0.05))
    se sample != None: publica sob Lock e atualiza _last_ok
    se acquire_pause > 0: stop_event.wait(acquire_pause) ou encerra
```
- **Decisão**: `request_stop()` faz `running=False`, `stop_event.set()` e `provider.close()`; `start()` chama `provider.open()`, limpa `stop_event`/`_is_stale`, seta `_last_ok` e inicia `ComponentMonitor[<id>]`.
- **Racional**: fechar o socket desbloqueia `recvfrom`; o event encerra a pausa do polling; restart é suportado.

### 4. Expiração única
- **Decisão**: em `get_telemetry()`, se `monotonic() - _last_ok > expiry_timeout`: retorna `provider.zero_payload()`; se `log_expiry`, emite um único `WARNING` na entrada em stale e `INFO` na recuperação.
- **Racional**: polling e listener diferem apenas na política, não no state machine.

### 5. Naming
- **Decisão**: classe `ComponentMonitor`; thread `ComponentMonitor[<id>]`; builder alias `ComponentBuilder`; política `ComponentPolicy`.
- **Racional**: `MonitorSlot`/`SlotPolicy`/`SlotBuilder` deixariam resíduo de nomenclatura do modelo antigo.

### 6. `receive_telemetry()` preservado
- **Decisão**: `FrameMonitor(TelemetryProvider)` declara `receive_telemetry() -> Optional[FrameTelemetry]`; `VulkanFrameMonitor.acquire()` converte para o dicionário canônico.
- **Racional**: mantém a simetria tipada dos demais provedores sem acoplar o slot ao tipo `FrameTelemetry`.

## Risks / Trade-offs

- **Preset trocado**: usar `listening()` para um polling esconde falhas (sem WARNING) → mitigar com docstrings explícitas e teste da matriz.
- **Fonte de eventos que não bloqueia**: `acquire_pause=0` viraria busy-loop → docstring exige que fontes de eventos bloqueiem ou retornem `None` com espera interna.
- **Restart**: `start()` após `stop()` precisa limpar `stop_event`/`_is_stale` e reabrir o provider → teste dedicado.
- **`close()` durante `acquire()`**: socket UDP desbloqueia; provedores de polling têm `close()` no-op e o `join(timeout=2.0)` limita a espera.

## Migration Plan

Cutover único em uma change: contrato → provedores → slot → builders → testes. Sem período de compatibilidade; `make daemon-tests` e `openspec validate` são os gates.

## Open Questions

Nenhuma.
