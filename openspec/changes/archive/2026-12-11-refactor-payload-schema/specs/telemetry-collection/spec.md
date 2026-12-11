# Spec Delta

## MODIFIED Requirements

### Requirement: Política de expiração por tipo de fonte

O `ComponentMonitor` SHALL zerar o snapshot quando `time.monotonic()` exceder a política configurada: monitores de polling usam `hardware.stale_timeout` e registram um único `WARNING` na entrada em *stale* mais `INFO` na recuperação; monitores de eventos usam `idle_timeout` de `2.0` segundos e zeram silenciosamente. O payload zerado SHALL manter as mesmas chaves e tipos do schema canônico do monitor.

#### Scenario: Timeout de inatividade de jogo não sinaliza falha

- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `ComponentMonitor.get_telemetry()` retorna o payload canônico zerado (`fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` em `0` e `fg_active` em `False`) sem emitir `WARNING`

### Requirement: Recepção de telemetria de quadros via UDP

O provedor `vulkan_frame` (`VulkanFrameMonitor`) SHALL escutar pacotes JSON via socket UDP em `127.0.0.1:9881` (ou porta configurada no monitor / `MONTRICS_LAYER_PORT`) sem gerenciar threads internamente, expondo `FrameTelemetry` como amostra tipada e deixando o reset por inatividade após `2.0` segundos a cargo do `ComponentMonitor` com política de listening, sem emitir `WARNING` de erro. Um ciclo sem pacote SHALL produzir ausência de amostra, não uma amostra zerada.

#### Scenario: Payload UDP com vírgula decimal

- **WHEN** um pacote UDP chega com campos numéricos usando vírgula decimal (ex.: `"ft_app":603,68`)
- **THEN** o `VulkanFrameMonitor` sanitiza e interpreta corretamente os valores numéricos em `FrameTelemetry` sem descartar o pacote

#### Scenario: Estado inicial e campos omitidos ou negativos no payload UDP

- **WHEN** o `ComponentMonitor` é consultado antes de qualquer pacote UDP, ou `VulkanFrameMonitor` recebe um JSON sem `fps_app_min`/`fps_out_min` ou com valores negativos (ex.: `-1`)
- **THEN** `ComponentMonitor.get_telemetry()` retorna `fps_app_min = 0` e `fps_out_min = 0` (ou valor inteiro `>= 0` enviado) sem propagar `-1`

#### Scenario: Timeout de inatividade de jogo

- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `ComponentMonitor.get_telemetry()` retorna o payload canônico zerado (`fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` em `0` e `fg_active` em `False`) sem sinalizar falha de monitor travado

## ADDED Requirements

### Requirement: Estabilidade do schema de payload entre amostra e estado zerado

Para cada tipo de monitor, o payload publicado SHALL conter exatamente as mesmas chaves e os mesmos tipos tanto quando há amostra válida quanto quando o estado é zerado, seja antes da primeira amostra ou após expiração, sem chaves ausentes, extras ou com tipo diferente.

#### Scenario: Estado zerado e amostra válida publicam o mesmo schema

- **WHEN** um monitor de GPU é consultado antes da primeira amostra e, em seguida, após receber uma amostra válida
- **THEN** ambas as leituras contêm `use`, `clock`, `temp`, `vram_use` e `vram_shared`, com inteiros zero no estado zerado e os valores coletados na amostra

#### Scenario: Tipo booleano preservado no estado zerado

- **WHEN** o monitor `vulkan_frame` expira por inatividade antes de qualquer pacote UDP
- **THEN** o payload contém `fg_active` como `False` booleano, e não como inteiro `0`, mantendo o tipo do schema canônico
