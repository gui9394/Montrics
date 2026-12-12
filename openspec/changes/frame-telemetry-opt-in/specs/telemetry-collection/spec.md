# Spec Delta

## MODIFIED Requirements

### Requirement: Recepção de telemetria de quadros via UDP

O provedor `vulkan_frame` SHALL escutar pacotes JSON via socket UDP em `127.0.0.1:9881` (ou porta configurada no monitor / `MONTRICS_LAYER_PORT`) sem gerenciar threads internamente, expondo `FrameTelemetry` como amostra tipada e deixando o reset por inatividade após `2.0` segundos a cargo do `ComponentMonitor` com política de listening, sem emitir `WARNING` de erro. Um ciclo sem pacote SHALL produzir ausência de amostra, não uma amostra zerada.

#### Scenario: Payload UDP com vírgula decimal

- **WHEN** um pacote UDP chega com campos numéricos usando vírgula decimal (ex.: `"ft_app":603,68`)
- **THEN** o provedor sanitiza e interpreta corretamente os valores numéricos em `FrameTelemetry` sem descartar o pacote

#### Scenario: Estado inicial e campos omitidos ou negativos no payload UDP

- **WHEN** o `ComponentMonitor` é consultado antes de qualquer pacote UDP, ou o provedor recebe um JSON sem `fps_app_min`/`fps_out_min` ou com valores negativos (ex.: `-1`)
- **THEN** `ComponentMonitor.get_telemetry()` retorna `fps_app_min = 0` e `fps_out_min = 0` (ou valor inteiro `>= 0` enviado) sem propagar `-1`

#### Scenario: Timeout de inatividade de jogo

- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `ComponentMonitor.get_telemetry()` retorna o payload canônico zerado (`fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` em `0` e `fg_active` em `False`) sem sinalizar falha de monitor travado

#### Scenario: Nenhum processo com opt-in apresenta frames

- **WHEN** nenhum processo com `MONTRICS_LAYER_ENABLE=1` cria dispositivo Vulkan e apresenta frames, mesmo com o Steam aberto ou o desktop em uso
- **THEN** nenhum pacote chega ao provedor, o monitor é reportado indisponível (`_status.frame = false` no payload agregado), o snapshot permanece canônico zerado e nenhum `WARNING` é registrado
