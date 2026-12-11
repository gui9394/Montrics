# Tasks

## 1. Contrato Único de Provedor

- [x] 1.1 Reescrever `TelemetryProvider` em `service/hardware_monitor/base.py` com `open()`/`close()` concretos no-op e `acquire()`/`zero_payload()` abstratos; remover a classe `ListenerProvider` e importar `Optional`.
- [x] 1.2 Renomear `collect()` para `acquire()` em `service/hardware_monitor/cpu/core.py`.
- [x] 1.3 Renomear `collect()` para `acquire()` em `service/hardware_monitor/memory/core.py`.
- [x] 1.4 Renomear `collect()` para `acquire()` em `service/hardware_monitor/gpu/core.py`.
- [x] 1.5 Renomear `collect()` para `acquire()` em `service/hardware_monitor/net/core.py`.
- [x] 1.6 Trocar a base de `FrameMonitor` para `TelemetryProvider` em `service/hardware_monitor/frame/core.py`, mantendo `FrameTelemetry` e `receive_telemetry()` abstrato.
- [x] 1.7 Renomear `receive()` para `acquire()` em `service/hardware_monitor/frame/vulkan_layer.py`, mantendo `open()`/`close()`/`parse_packet()`/`receive_telemetry()`/`zero_payload()` e o arredondamento de `ft_app`/`ft_out`.

## 2. Slot Único

- [x] 2.1 Adicionar a dataclass congelada `ComponentPolicy` (`acquire_pause`, `expiry_timeout`, `log_expiry`) em `service/hardware_monitor/slots.py`.
- [x] 2.2 Substituir `MonitorSlot`/`PollingSlot`/`ListenerSlot` por `ComponentMonitor` concreto com `_thread`, `_lock`, `_stop_event`, `_latest_data`, `_last_ok`, `_is_stale`.
- [x] 2.3 Implementar `start()` (abre provider, limpa estado, thread `ComponentMonitor[<id>]`), `request_stop()` (flag + event + `close()`) e `join()` em `ComponentMonitor`.
- [x] 2.4 Implementar `_loop()` chamando `provider.acquire()`, publicando amostra não nula sob `Lock`, com pausa opcional e `ERROR` + backoff em exceção (silencioso após stop).
- [x] 2.5 Implementar `get_telemetry()` com expiração única (`time.monotonic()`), `WARNING`/`INFO` somente quando `log_expiry` e retorno de `zero_payload()`.
- [x] 2.6 Adicionar os classmethods `polling()` e `listening()` com os limites de `acquire_pause`/`expiry_timeout` e o `log_expiry` correto.
- [x] 2.7 Atualizar os cinco builders de `service/hardware_monitor/hardware_monitor.py` para os presets e renomear o alias `SlotBuilder` para `ComponentBuilder`.
- [x] 2.8 Atualizar `service/hardware_monitor/__init__.py` para exportar `ComponentMonitor`/`ComponentPolicy` e remover `MonitorSlot`, `PollingSlot`, `ListenerSlot` e `ListenerProvider`.

## 3. Testes

- [x] 3.1 Trocar `mon.collect()` por `mon.acquire()` em `service/tests/test_hardware_telemetry.py` (dois asserts).
- [x] 3.2 Trocar `mon.collect()` por `mon.acquire()` em `service/tests/test_net_monitor.py`.
- [x] 3.3 Reescrever `service/tests/test_monitor_slots.py` para o contrato `acquire()` e a matriz do slot único: preset polling, preset listening, expiração com e sem log, restart, exceção de `acquire()` e leitura concorrente.
- [x] 3.4 Atualizar `service/tests/test_vulkan_layer.py` para `ComponentMonitor.listening(...)` e para o nome de thread `ComponentMonitor[<id>]`.

## 4. Verificação Final

- [x] 4.1 Executar `make daemon-tests` e confirmar a suíte completa verde.
- [x] 4.2 Executar `openspec validate unify-monitor-slot --json` e confirmar ausência de issues.
