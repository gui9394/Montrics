# Proposal

## Why

Hoje o daemon achata três situações distintas — nunca coletou, thread travada, timeout de inatividade — em valores `0` idênticos a uma medição real, então o firmware não distingue "GPU em repouso" de "GPU sumiu" e exibe zeros plausíveis. Ao mesmo tempo, `TelemetryProvider[T]` carrega uma TypeVar que nunca é propagada além de `NullTelemetryProvider`, custando cerimônia sem ganho estático.

## What Changes

- Remover o parâmetro genérico `T` de `TelemetryProvider` e `NullTelemetryProvider`, mantendo `acquire()` retornando `Optional[...]` — `None` continua sendo o sinal de "sem amostra nesta tentativa".
- Expor a disponibilidade de cada monitor no `ComponentMonitor` (marcar `_is_stale` incondicionalmente e adicionar `get_snapshot()`), **sem** alterar o payload canônico zerado.
- Fazer `HardwareMonitor.get_telemetry()` publicar a chave reservada `_status` no topo do pacote `data`, mapeando cada monitor id para um booleano de disponibilidade, sempre com o conjunto completo de ids.
- Fazer o firmware empurrar `LV_CHART_POINT_NONE` para séries cujo monitor esteja com `_status` falso, em vez de plotar zero, preservando a autoescala que já ignora NONE.
- Documentar o padrão de layout: `condition: "_status.<id>"` em widgets de valor e `condition: "_status.<id> <= 0"` em widgets placeholder (mensagem/ícone de indisponível).

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `telemetry-collection`: nova requirement expondo a disponibilidade por monitor na leitura agregada, reafirmando que o snapshot zerado permanece como está (schema canônico intacto).
- `serial-protocol`: nova requirement da chave reservada `_status` no pacote `data`, com o contrato de que o daemon a envia sempre completa e o firmware a ignora fora das condições de layout.
- `dynamic-layout-engine`: nova requirement de que série de gráfico com monitor indisponível publica gap real (`LV_CHART_POINT_NONE`) em vez de zero, e de que condições sobre `_status` funcionam com os operadores já existentes.
- `daemon-config`: a requirement de validação de identificadores de monitores passa a reservar também `_status`, rejeitando esse id em `config.yml`.

## Impact

- `service/hardware_monitor/base.py`, `service/hardware_monitor/component_monitor.py`, `service/hardware_monitor/hardware_monitor.py` e seus testes.
- `firmware/ESP32-2432S028/src/ui/ui_binding_manager.cpp` (regra de gap por monitor) e a documentação de layout.
- Nenhuma dependência nova; schema zerado, enquadramento serial e handshake permanecem inalterados.

## Fora de escopo

- Ausência por campo (métrica individual `null` dentro de um monitor): a granularidade desta change é por monitor inteiro.
- Alterar a requirement "Estabilidade do schema de payload entre amostra e estado zerado" ou o formato do payload canônico zerado.
- Predicado novo no parser de expressões do firmware (`?chave`): as condições usam os operadores existentes sobre `_status`.
- Alterações no protocolo de `layout_config`, handshake, rotação ou watcher de inatividade.
