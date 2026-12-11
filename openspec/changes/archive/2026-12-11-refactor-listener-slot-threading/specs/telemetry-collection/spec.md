## MODIFIED Requirements

### Requirement: Isolamento de execução e timeout por monitor
O `HardwareMonitor` SHALL executar cada monitor de polling em thread daemon isolada *single-flight* (`PollingSlot`) e cada monitor orientado a eventos em thread daemon isolada no `ListenerSlot` (chamando `open()`, `receive()` e `close()` no provedor, com `idle_timeout` padrão de `2.0` segundos via `time.monotonic()`), garantindo que o bloqueio de um monitor não congele os demais e zerando o snapshot de polling após `hardware.stale_timeout` ou de listener após `idle_timeout`.

#### Scenario: Monitor de polling travado não congela os demais monitores
- **WHEN** o provedor de `gpu` bloqueia por mais que `hardware.stale_timeout` (`2000` ms) enquanto `cpu`, `ram` e `net` respondem normalmente
- **THEN** `HardwareMonitor.get_telemetry()` continua retornando valores atualizados para `cpu`, `ram` e `net`, retorna o payload zerado para `gpu`, registra um único `WARNING` na entrada em *stale* e registra `INFO` ao recuperar

#### Scenario: Polling single-flight sem empilhamento de chamadas
- **WHEN** uma coleta anterior de um monitor de polling ainda está em execução ao vencer o próximo `poll_interval`
- **THEN** o `PollingSlot` aguarda a conclusão da coleta em andamento antes de iniciar a próxima, sem disparar chamadas concorrentes no mesmo provedor

#### Scenario: ListenerSlot gerencia thread e ciclo de vida do provedor de eventos
- **WHEN** `ListenerSlot.start()` e `ListenerSlot.stop()` são chamados para um `ListenerProvider`
- **THEN** o `ListenerSlot` abre o provedor via `open()`, inicia a thread daemon `ListenerSlot-<id>` consumindo `receive()` e, ao parar, sinaliza encerramento, chama `close()` para desbloquear I/O e aguarda o término da thread via `join()`

### Requirement: Recepção de telemetria de quadros via UDP
O provedor `vulkan_frame` (`VulkanFrameMonitor`) SHALL escutar pacotes JSON via socket UDP em `127.0.0.1:9881` (ou porta configurada no monitor / `MONTRICS_LAYER_PORT`) sem gerenciar threads internamente, expondo `FrameTelemetry` e dicionário canônico via `receive_telemetry()`/`receive()`, garantindo métricas `>= 0` com fallback para vírgula decimal e deixando o reset por inatividade após `2.0` segundos a cargo do `ListenerSlot` sem emitir `WARNING` de erro.

#### Scenario: Payload UDP com vírgula decimal
- **WHEN** um pacote UDP chega com campos numéricos usando vírgula decimal (ex.: `"ft_app":603,68`)
- **THEN** o `VulkanFrameMonitor` sanitiza e interpreta corretamente os valores numéricos em `FrameTelemetry` sem descartar o pacote

#### Scenario: Estado inicial e campos omitidos ou negativos no payload UDP
- **WHEN** `ListenerSlot` é consultado antes de qualquer pacote UDP, ou `VulkanFrameMonitor` recebe um JSON sem `fps_app_min`/`fps_out_min` ou com valores negativos (ex.: `-1`)
- **THEN** `get_telemetry()` retorna `fps_app_min = 0` e `fps_out_min = 0` (ou valor inteiro `>= 0` enviado) sem propagar `-1`

#### Scenario: Timeout de inatividade de jogo
- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `ListenerSlot.get_telemetry()` redefine o retorno para `zero_payload()` (`fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` em `0` e `fg_active` em `False`) sem sinalizar falha de monitor travado

### Requirement: Sincronização thread-safe nos monitores de quadros
O `ListenerSlot` SHALL proteger atualizações, leituras e expiração por `idle_timeout` (`time.monotonic()`) das métricas de quadros com exclusão mútua (`threading.Lock`) para evitar estados parciais entre threads.

#### Scenario: Leitura concorrente durante atualização e timeout
- **WHEN** a thread do `ListenerSlot` atualiza métricas simultaneamente à chamada de `get_telemetry()` pelo `HardwareMonitor`
- **THEN** o snapshot retornado contém métricas consistentes de um único estado sem mistura entre pacotes ou reset parcial
