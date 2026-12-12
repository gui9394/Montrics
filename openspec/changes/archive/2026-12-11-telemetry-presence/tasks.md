# Tasks

## 1. Contrato de provedor e disponibilidade (service)

- [x] 1.1 Remover `TypeVar`/`Generic` de `TelemetryProvider` e `NullTelemetryProvider` em `service/hardware_monitor/base.py`, mantendo `acquire() -> Optional[Any]` e `telemetry_type` como atributo de instância — verificar com `poetry -C service run pytest tests/test_payload_contract.py -q` e `pyright hardware_monitor` sem erros
- [x] 1.2 Adicionar `ComponentMonitor.get_snapshot() -> tuple[dict, bool]` com `_is_stale` marcado na expiração independentemente de `log_expiry`, mantendo `get_telemetry()` como delegação — verificar com novo caso em `tests/test_component_monitor.py` cobrindo cold start e expiração, mais `pytest tests/test_component_monitor.py -q`
- [x] 1.3 Adicionar `HardwareMonitor.snapshot()` devolvendo payloads e mapa de disponibilidade completo por id configurado, com `get_telemetry()` delegando à primeira parte — verificar com caso em `tests/test_component_monitor.py` que compara `snapshot()[1]` a `False` para monitor sem amostra e `True` após amostra
- [x] 1.4 Incluir `_status` no pacote montado por `SerialDevice._format_telemetry_payload`/`_run_loop` a partir de `snapshot()` — verificar com caso em `tests/test_serial_device.py` afirmando `_status` com todos os ids e `type: data` no mesmo frame
- [x] 1.5 Documentar no docstring/README do pacote o contrato de `get_snapshot()` e do namespace reservado `_status` — verificar que o texto cita os dois campos e não contradiz as specs do change

## 2. Configuração: id reservado

- [x] 2.1 Adicionar `"_status"` a `RESERVED_MONITOR_IDS` em `service/config/models.py` — verificar com caso em `tests/test_config.py` parametrizando `_status` junto dos ids reservados existentes e rodando `pytest tests/test_config.py -q`

## 3. Firmware: gap por disponibilidade

- [x] 3.1 No ramo de chart de `UIBinding_ApplyData` (`firmware/ESP32-2432S028/src/ui/ui_binding_manager.cpp`), extrair o primeiro segmento de `expr.key` e empurrar `LV_CHART_POINT_NONE` quando `_status[segmento]` for `false`, sem atualizar `raw_history` — verificar compilando com `pio run -e esp32dev` na pasta do firmware
- [ ] 3.2 Tratar `_status` ausente como disponível (daemon antigo) — verificar com envio de pacote sem `_status` via `scripts/test_sender.py` e ausência de gap na tela
- [ ] 3.3 Verificar no hardware o comportamento completo: pacote com `_status.gpu = false` produz gap nas séries `gpu.*`, `_status.gpu = true` com `gpu.use = 0` plota zero, e a autoescala ignora o gap — verificar observando a tela com `scripts/test_sender.py`

## 4. Layout, docs e ferramentas

- [x] 4.1 Documentar em `docs/layout.md` o padrão de visibilidade por disponibilidade (`condition: "_status.<id>"` em widgets de valor e `condition: "_status.<id> <= 0"` em placeholders) — verificar reproduzindo as condições com o pacote de `scripts/test_sender.py` e confirmando que os widgets alternam
- [x] 4.2 Incluir `_status` nos pacotes gerados por `scripts/preview_layout.py` e `scripts/test_sender.py` — verificar com `pytest tests/test_preview_expressions.py -q` e regeneração de uma prévia PNG
- [x] 4.3 Documentar em `docs/layout.md` a limitação de série que soma monitores distintos (`cpu.x + gpu.y`) usando apenas o primeiro segmento para decidir o gap — verificar que o texto cita a regra e o exemplo de expressão

## 5. Integração

- [x] 5.1 Rodar a suíte completa do service (`poetry -C service run pytest -q`) e o build do firmware (`pio run -e esp32dev`), confirmando verde nos dois — verificar com a saída dos dois comandos
- [x] 5.2 Validar o change com `openspec validate telemetry-presence --strict` após implementação — verificar a saída do comando

## Workflow follow-up

- Arquivar o change após revisão e verificação no hardware.
