## MODIFIED Requirements

### Requirement: Recepção de telemetria de quadros via UDP
O `VulkanFrameMonitor` SHALL escutar pacotes JSON via socket UDP em `127.0.0.1:9881` (ou porta em `MONTRICS_LAYER_PORT`), inicializar e usar `0` como valor padrão para `fps_app_min` e `fps_out_min`, garantir valores não negativos (`>= 0`) caso campos ausentes ou negativos cheguem no payload UDP, suportar fallback para números decimais formatados com vírgula e resetar todas as métricas (incluindo `fps_app_min` e `fps_out_min`) para `0` após 2 segundos sem pacotes.

#### Scenario: Payload UDP com vírgula decimal
- **WHEN** um pacote UDP chega com campos numéricos usando vírgula decimal (ex.: `"ft_app":603,68`)
- **THEN** o `VulkanFrameMonitor` sanitiza e interpreta corretamente os valores numéricos sem descartar o pacote

#### Scenario: Estado inicial e campos omitidos ou negativos no payload UDP
- **WHEN** `VulkanFrameMonitor` ou `FrameTelemetry` é instanciado antes de qualquer pacote UDP, ou recebe um JSON sem `fps_app_min`/`fps_out_min` ou com valores negativos (ex.: `-1`)
- **THEN** `get_telemetry()` retorna `fps_app_min = 0` e `fps_out_min = 0` (ou valor inteiro `>= 0` enviado) sem propagar `-1`

#### Scenario: Timeout de inatividade de jogo
- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `get_telemetry()` redefine `fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` para `0` e `fg_active` para `False`
