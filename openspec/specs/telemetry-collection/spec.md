# telemetry-collection Specification

## Purpose

Coleta periódica de métricas de CPU, RAM, GPU, VRAM e taxa de quadros no host Linux pelo `HardwareMonitor`.

## Requirements

### Requirement: Coleta de telemetria de CPU por socket no Linux
O provedor `cpu` (`socket_id` opcional, padrão `0`) SHALL coletar uso de CPU (%), frequência (MHz) e temperatura (°C) isolados por pacote físico (`physical_package_id`) utilizando leitura stateless (`psutil.cpu_times(percpu=True)`) e `/sys/devices/system/cpu/cpu*/topology/physical_package_id`, sem estado global compartilhado entre instâncias.

#### Scenario: Sistema multi-socket com dois monitores de CPU
- **WHEN** `config.yml` declara dois monitores `type: cpu` com `socket_id: 0` e `socket_id: 1`
- **THEN** cada instância calcula `use` (%) exclusivamente a partir das CPUs lógicas do seu `physical_package_id`, mantém estado anterior próprio e lê `clock` (MHz) e `temp` (°C) do respectivo socket sem interferência entre threads

### Requirement: Coleta de telemetria de memória RAM e Swap no Linux
O provedor `memory` SHALL coletar uso de memória RAM e memória Swap em bytes via `psutil.virtual_memory()` e `psutil.swap_memory()`, expondo `use` e `swap` em megabytes (`MB`, arredondados por `1024^2`) no payload de contribuição (ou `0` em caso de falha ou ausência de swap).

#### Scenario: Coleta de memória RAM e Swap em uso
- **WHEN** um monitor `type: memory` coleta `virtual_memory().used = 8589934592` e `swap_memory().used = 536870912`
- **THEN** sua contribuição retorna `{"use": 8192, "swap": 512}`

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

### Requirement: Composição dinâmica do payload por registro de monitores
O `HardwareMonitor` SHALL instanciar dinamicamente os slots de monitores a partir do mapa `monitors` de `DaemonConfig` via registro por `type` e agregar suas contribuições em um dicionário indexado pelo `id` de cada monitor.

#### Scenario: Múltiplas instâncias do mesmo tipo com IDs distintos
- **WHEN** `config.yml` declara `gpu0` (`type: amd_gpu`, `gpu_id: "0000:03:00.0"`) e `gpu1` (`type: amd_gpu`, `gpu_id: "0000:0c:00.0"`)
- **THEN** `HardwareMonitor.get_telemetry()` retorna um dicionário contendo simultaneamente as chaves `"gpu0"` e `"gpu1"` com suas respectivas métricas isoladas

### Requirement: Descoberta e coleta de GPU AMD no Linux
O provedor `amd_gpu` com `AmdLinuxGpuDeviceFinder` SHALL descobrir GPUs AMD em `/sys/class/drm/card*/device` (com `timeout` na consulta opcional a `lspci`), validar `gpu_id` quando houver múltiplas GPUs e coletar `use` (%), `clock` (MHz), `temp` (°C), `vram_use` (`MB`) e `vram_shared` (`MB`) para sua chave de contribuição.

#### Scenario: Múltiplas GPUs sem `gpu_id` configurado
- **WHEN** mais de uma GPU AMD é detectada e um monitor `amd_gpu` está com `gpu_id` vazio
- **THEN** o provedor registra os PCI Bus IDs disponíveis e lança `ValueError` na inicialização da instância sem impedir a declaração explícita de múltiplas entradas `amd_gpu` com `gpu_id`

#### Scenario: Separação entre VRAM dedicada e memória compartilhada (GTT)
- **WHEN** `AmdLinuxGpuDevice` lê `mem_info_vram_used` (`4294967296`) e `mem_info_gtt_used` (`1073741824`) no sysfs
- **THEN** a contribuição do monitor contém `vram_use: 4096` (dedicada em MB) e `vram_shared: 1024` (compartilhada/GTT em MB) sem pré-somá-los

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

### Requirement: Coleta de taxa de transferência de rede no Linux
O provedor `net` do `HardwareMonitor` SHALL medir e somar as taxas instantâneas `down` e `up` em `KB/s` exclusivamente das interfaces configuradas na lista `interfaces` daquela instância de monitor, usando deltas monotônicos via `psutil` e retornando `0` na primeira amostra, após reset ou quando `interfaces` estiver vazia.

#### Scenario: Agregação apenas das interfaces configuradas
- **WHEN** uma instância `net` define `interfaces: ["enp4s0", "wlp5s0"]` e o intervalo registra tráfego em `enp4s0`, `wlp5s0`, `lo` e `docker0`
- **THEN** o snapshot daquele monitor soma apenas `enp4s0` e `wlp5s0` para calcular `down` e `up` em `KB/s`, ignorando `lo`, `docker0` e demais interfaces

#### Scenario: Configuração vazia ou reset de contador
- **WHEN** `interfaces` está vazia ou o contador de uma interface configurada diminui após reset
- **THEN** o provedor registra `WARNING` listando as interfaces disponíveis (quando `interfaces` estiver vazia) e retorna `0` sem interromper o daemon nem produzir valores negativos

#### Scenario: Dois monitores de rede independentes
- **WHEN** `config.yml` declara `wan` (`type: net`, `interfaces: ["enp4s0"]`) e `wifi` (`type: net`, `interfaces: ["wlp5s0"]`)
- **THEN** cada monitor mede apenas suas interfaces configuradas e publica independentemente `"wan": {"down": ..., "up": ...}` e `"wifi": {"down": ..., "up": ...}`
