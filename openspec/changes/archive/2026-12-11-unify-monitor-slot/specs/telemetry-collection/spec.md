## REMOVED Requirements

### Requirement: Isolamento de execução e timeout por monitor
**Reason**: `PollingSlot`/`ListenerSlot` foram substituídos por um slot único com política; a separação em dois tipos deixou de existir.
**Migration**: configurações continuam iguais (`hardware.poll_interval`/`hardware.stale_timeout` e `idle_timeout` de `2.0s`); o comportamento observável é preservado pelos requisitos adicionados abaixo.

## ADDED Requirements

### Requirement: Isolamento de execução e timeout por componente
O `HardwareMonitor` SHALL executar cada monitor configurado em uma instância isolada de `ComponentMonitor`, com thread daemon própria (`ComponentMonitor[<id>]`) e *single-flight* por provedor, garantindo que o bloqueio de um monitor não congele os demais.

#### Scenario: Monitor de polling travado não congela os demais monitores
- **WHEN** o provedor de `gpu` bloqueia por mais que `hardware.stale_timeout` (`2000` ms) enquanto `cpu`, `ram` e `net` respondem normalmente
- **THEN** `HardwareMonitor.get_telemetry()` continua retornando valores atualizados para `cpu`, `ram` e `net`, retorna o payload zerado para `gpu`, registra um único `WARNING` na entrada em *stale* e registra `INFO` ao recuperar

#### Scenario: Single-flight sem empilhamento de chamadas
- **WHEN** uma aquisição anterior de um monitor ainda está em execução ao vencer o próximo `poll_interval`
- **THEN** o `ComponentMonitor` aguarda a conclusão da aquisição em andamento antes de iniciar a próxima, sem disparar chamadas concorrentes no mesmo provedor

### Requirement: Política de expiração por tipo de fonte
O `ComponentMonitor` SHALL zerar o snapshot via `zero_payload()` quando `time.monotonic()` exceder a política configurada: monitores de polling usam `hardware.stale_timeout` e registram um único `WARNING` na entrada em *stale* mais `INFO` na recuperação; monitores de eventos usam `idle_timeout` de `2.0` segundos e zeram silenciosamente.

#### Scenario: Timeout de inatividade de jogo não sinaliza falha
- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `ComponentMonitor.get_telemetry()` retorna `zero_payload()` (`fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` em `0` e `fg_active` em `False`) sem emitir `WARNING`

### Requirement: Ciclo de vida do ComponentMonitor
O `ComponentMonitor` SHALL abrir o provedor via `open()` no `start()`, iniciar uma thread daemon `ComponentMonitor[<id>]` consumindo `acquire()` e, no `stop()`, sinalizar encerramento, chamar `close()` para desbloquear I/O e aguardar o término da thread via `join()`.

#### Scenario: ComponentMonitor gerencia thread e ciclo de vida do provedor
- **WHEN** `ComponentMonitor.start()` e `ComponentMonitor.stop()` são chamados
- **THEN** o slot abre o provedor, inicia a thread daemon `ComponentMonitor[<id>]`, e ao parar sinaliza encerramento, chama `close()` e aguarda o `join()`

## MODIFIED Requirements

### Requirement: Recepção de telemetria de quadros via UDP
O provedor `vulkan_frame` (`VulkanFrameMonitor`) SHALL escutar pacotes JSON via socket UDP em `127.0.0.1:9881` (ou porta configurada no monitor / `MONTRICS_LAYER_PORT`) sem gerenciar threads internamente, expondo `FrameTelemetry` via `receive_telemetry()` e o dicionário canônico via `acquire()`, garantindo métricas `>= 0` com fallback para vírgula decimal e deixando o reset por inatividade após `2.0` segundos a cargo do `ComponentMonitor` com política de listening, sem emitir `WARNING` de erro.

#### Scenario: Payload UDP com vírgula decimal
- **WHEN** um pacote UDP chega com campos numéricos usando vírgula decimal (ex.: `"ft_app":603,68`)
- **THEN** o `VulkanFrameMonitor` sanitiza e interpreta corretamente os valores numéricos em `FrameTelemetry` sem descartar o pacote

#### Scenario: Estado inicial e campos omitidos ou negativos no payload UDP
- **WHEN** o `ComponentMonitor` é consultado antes de qualquer pacote UDP, ou `VulkanFrameMonitor` recebe um JSON sem `fps_app_min`/`fps_out_min` ou com valores negativos (ex.: `-1`)
- **THEN** `get_telemetry()` retorna `fps_app_min = 0` e `fps_out_min = 0` (ou valor inteiro `>= 0` enviado) sem propagar `-1`

#### Scenario: Timeout de inatividade de jogo
- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `ComponentMonitor.get_telemetry()` redefine o retorno para `zero_payload()` (`fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` em `0` e `fg_active` em `False`) sem sinalizar falha de monitor travado

### Requirement: Sincronização thread-safe nos monitores de quadros
O `ComponentMonitor` SHALL proteger atualizações, leituras e expiração por `idle_timeout` (`time.monotonic()`) das métricas de quadros com exclusão mútua (`threading.Lock`) para evitar estados parciais entre threads.

#### Scenario: Leitura concorrente durante atualização e timeout
- **WHEN** a thread do `ComponentMonitor` atualiza métricas simultaneamente à chamada de `get_telemetry()` pelo `HardwareMonitor`
- **THEN** o snapshot retornado contém métricas consistentes de um único estado sem mistura entre pacotes ou reset parcial
