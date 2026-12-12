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

O `ComponentMonitor` SHALL zerar o snapshot quando `time.monotonic()` exceder a política configurada: monitores de polling usam `hardware.stale_timeout` e registram um único `WARNING` na entrada em *stale* mais `INFO` na recuperação; monitores de eventos usam `idle_timeout` de `2.0` segundos e zeram silenciosamente. O payload zerado SHALL manter as mesmas chaves e tipos do schema canônico do monitor.

#### Scenario: Timeout de inatividade de jogo não sinaliza falha

- **WHEN** nenhum pacote UDP é recebido por mais de 2,0 segundos
- **THEN** `ComponentMonitor.get_telemetry()` retorna o payload canônico zerado (`fps_app`, `fps_out`, frametimes, `fps_app_min` e `fps_out_min` em `0` e `fg_active` em `False`) sem emitir `WARNING`

### Requirement: Ciclo de vida do ComponentMonitor

O `ComponentMonitor` SHALL abrir o provedor via `open()` no `start()`, iniciar uma thread daemon `ComponentMonitor[<id>]` consumindo `read()` e, no `stop()`, sinalizar encerramento, chamar `close()` para desbloquear I/O e aguardar o término da thread via `join()`.

#### Scenario: ComponentMonitor gerencia thread e ciclo de vida do provedor

- **WHEN** `ComponentMonitor.start()` e `ComponentMonitor.stop()` são chamados
- **THEN** o slot abre o provedor, inicia a thread daemon `ComponentMonitor[<id>]`, consome `read()` no laço, e ao parar sinaliza encerramento, chama `close()` e aguarda o `join()`

### Requirement: Composição dinâmica do payload por registro de monitores

O `HardwareMonitor` SHALL instanciar dinamicamente os slots de monitores a partir do mapa `monitors` de `DaemonConfig` via registro por `type` e agregar suas contribuições em um dicionário indexado pelo `id` de cada monitor.

#### Scenario: Múltiplas instâncias do mesmo tipo com IDs distintos

- **WHEN** `config.yml` declara `gpu0` (`type: gpu`, `gpu_id: "0000:03:00.0"`) e `gpu1` (`type: gpu`, `gpu_id: "0000:0c:00.0"`)
- **THEN** `HardwareMonitor.get_telemetry()` retorna um dicionário contendo simultaneamente as chaves `"gpu0"` e `"gpu1"` com suas respectivas métricas isoladas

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

### Requirement: Sincronização thread-safe nos monitores de quadros
O `ComponentMonitor` SHALL proteger atualizações, leituras e expiração por `idle_timeout` (`time.monotonic()`) das métricas de quadros com exclusão mútua (`threading.Lock`) para evitar estados parciais entre threads.

#### Scenario: Leitura concorrente durante atualização e timeout
- **WHEN** a thread do `ComponentMonitor` atualiza métricas simultaneamente à chamada de `get_telemetry()` pelo `HardwareMonitor`
- **THEN** o snapshot retornado contém métricas consistentes de um único estado sem mistura entre pacotes ou reset parcial

### Requirement: Coleta de taxa de transferência de rede no Linux

O provedor `network` do `HardwareMonitor` SHALL medir e somar as taxas instantâneas `down` e `up` em `KB/s` exclusivamente das interfaces configuradas na lista `interfaces` daquela instância de monitor, usando deltas monotônicos via `psutil` e retornando `0` na primeira amostra, após reset ou quando `interfaces` estiver vazia.

#### Scenario: Agregação apenas das interfaces configuradas

- **WHEN** uma instância `network` define `interfaces: ["enp4s0", "wlp5s0"]` e o intervalo registra tráfego em `enp4s0`, `wlp5s0`, `lo` e `docker0`
- **THEN** o snapshot daquele monitor soma apenas `enp4s0` e `wlp5s0` para calcular `down` e `up` em `KB/s`, ignorando `lo`, `docker0` e demais interfaces

#### Scenario: Configuração vazia ou reset de contador

- **WHEN** `interfaces` estiver vazia ou o contador de uma interface configurada diminuir após reset
- **THEN** o provedor registra `WARNING` listando as interfaces disponíveis (quando `interfaces` estiver vazia) e retorna `0` sem interromper o daemon nem produzir valores negativos

#### Scenario: Dois monitores de rede independentes

- **WHEN** `config.yml` declara `wan` (`type: network`, `interfaces: ["enp4s0"]`) e `wifi` (`type: network`, `interfaces: ["wlp5s0"]`)
- **THEN** cada monitor mede apenas suas interfaces configuradas e publica independentemente `"wan": {"down": ..., "up": ...}` e `"wifi": {"down": ..., "up": ...}`

### Requirement: Estabilidade do schema de payload entre amostra e estado zerado

Para cada tipo de monitor, o payload publicado SHALL conter exatamente as mesmas chaves e os mesmos tipos tanto quando há amostra válida quanto quando o estado é zerado, seja antes da primeira amostra ou após expiração, sem chaves ausentes, extras ou com tipo diferente.

#### Scenario: Estado zerado e amostra válida publicam o mesmo schema

- **WHEN** um monitor de GPU é consultado antes da primeira amostra e, em seguida, após receber uma amostra válida
- **THEN** ambas as leituras contêm `use`, `clock`, `temp`, `vram_use` e `vram_shared`, com inteiros zero no estado zerado e os valores coletados na amostra

#### Scenario: Tipo booleano preservado no estado zerado

- **WHEN** o monitor `vulkan_frame` expira por inatividade antes de qualquer pacote UDP
- **THEN** o payload contém `fg_active` como `False` booleano, e não como inteiro `0`, mantendo o tipo do schema canônico

### Requirement: Coleta de GPU por PCI ID fixo e fabricante

O provedor `gpu` SHALL resolver o dispositivo em `/sys/bus/pci/devices/<gpu_id>` a partir do `gpu_id` no formato PCI, ler o arquivo `vendor` e instanciar a implementação do fabricante antes de coletar `use` (%), `clock` (MHz), `temp` (°C), `vram_use` (MB) e `vram_shared` (MB) diretamente dos atributos sysfs, sem descoberta de GPUs e sem consulta a `lspci`.

#### Scenario: Coleta de GPU AMD por PCI ID fixo

- **WHEN** `config.yml` declara `gpu` (`type: gpu`, `gpu_id: "0000:03:00.0"`), o vendor é `0x1002` e o sysfs expõe `gpu_busy_percent`, `mem_info_vram_used` e `mem_info_gtt_used`
- **THEN** a contribuição contém `use`, `clock`, `temp`, `vram_use` e `vram_shared` lidos do dispositivo correspondente, sem varrer outras GPUs

#### Scenario: Separação entre VRAM dedicada e memória compartilhada (GTT)

- **WHEN** o dispositivo lê `mem_info_vram_used` (`4294967296`) e `mem_info_gtt_used` (`1073741824`) no sysfs
- **THEN** a contribuição do monitor contém `vram_use: 4096` (dedicada em MB) e `vram_shared: 1024` (compartilhada/GTT em MB) sem pré-somá-los

### Requirement: Monitor de GPU sem gpu_id configurado

Quando `gpu_id` estiver vazio, o monitor `gpu` SHALL publicar o payload canônico zerado e registrar um `WARNING`, mantendo o daemon e os demais monitores ativos.

#### Scenario: GPU não configurada

- **WHEN** `config.yml` declara `gpu` (`type: gpu`, `gpu_id: ""`)
- **THEN** o payload de `gpu` contém `use`, `clock`, `temp`, `vram_use` e `vram_shared` em `0` e o daemon continua iniciando normalmente

### Requirement: Fabricante de GPU sem implementação

Quando o arquivo `vendor` do dispositivo não corresponder a uma implementação registrada, a construção do monitor `gpu` SHALL registrar `WARNING` identificando o fabricante e o `gpu_id`, usar o provedor nulo com o schema canônico zerado e manter o daemon ativo.

#### Scenario: GPU NVIDIA sem implementação

- **WHEN** `gpu_id` aponta para um dispositivo com `vendor` `0x10de` e não há implementação NVIDIA registrada
- **THEN** o monitor `gpu` registra `WARNING` citando vendor e `gpu_id`, publica o payload canônico zerado com indisponibilidade e o daemon continua servindo os demais monitores

### Requirement: Disponibilidade por monitor na leitura agregada

O `ComponentMonitor` SHALL expor se possui amostra válida no instante da leitura, distinguindo "nunca coletou" e "expirou" de uma amostra real, sem alterar o snapshot zerado publicado. A leitura agregada SHALL informar a disponibilidade de cada monitor configurado, sempre com o conjunto completo de ids.

#### Scenario: Monitor de polling expira por stale_timeout

- **WHEN** o monitor `gpu` não publica amostra válida por mais que `hardware.stale_timeout` e a leitura agregada é consultada
- **THEN** `gpu` é reportado como indisponível e seu payload continua canônico zerado, com as mesmas chaves e tipos de uma amostra real

#### Scenario: Monitor de eventos expira por inatividade

- **WHEN** o monitor `vulkan_frame` fica mais de `2.0` segundos sem pacote UDP
- **THEN** ele é reportado como indisponível, mantém o payload canônico zerado e não emite `WARNING`

#### Scenario: Recuperação de monitor indisponível

- **WHEN** um monitor indisponível volta a publicar amostra válida
- **THEN** a leitura seguinte o reporta como disponível, com `INFO` de recuperação apenas para monitores de polling

#### Scenario: Estado inicial antes da primeira amostra

- **WHEN** a leitura agregada é consultada antes de qualquer amostra de um monitor configurado
- **THEN** esse monitor é reportado como indisponível desde o primeiro instante

### Requirement: Registro explícito de fallback na construção de providers

Quando um builder não conseguir instanciar um provedor adequado para a plataforma ou o fabricante, ele SHALL registrar uma linha de log com o `id` do monitor, o motivo e o provedor nulo resultante, sem interromper o daemon nem os demais monitores. Ausência de suporte do ambiente SHALL usar `WARNING`; configuração inválida SHALL usar `ERROR`.

#### Scenario: Plataforma sem implementação

- **WHEN** o daemon inicia em um SO sem implementação de provedor para `cpu`, `memory`, `network` ou `gpu`
- **THEN** cada monitor afetado registra um `WARNING` citando o id e a plataforma, publica o schema canônico zerado e reporta indisponibilidade, mantendo o daemon ativo

#### Scenario: Dois monitores do mesmo tipo

- **WHEN** dois monitores declarados no mesmo tipo caem no fallback por falta de suporte do ambiente
- **THEN** cada um produz sua própria linha de log com o seu id, permitindo distinguir qual monitor foi degradado

#### Scenario: Exceção inesperada não é mascarada

- **WHEN** um builder falha por um erro inesperado, que não seja ausência de suporte nem configuração inválida
- **THEN** o erro é registrado com `ERROR` e rastro completo e propagado, sem ser substituído por provedor nulo

### Requirement: gpu_id inválido usa provedor nulo

Quando `gpu_id` tiver formato inválido ou não corresponder a um dispositivo PCI existente, a construção do monitor `gpu` SHALL registrar `ERROR` identificando o `gpu_id`, usar o provedor nulo com o schema canônico zerado e manter o daemon e os demais monitores ativos.

#### Scenario: PCI ID inexistente

- **WHEN** `config.yml` declara `gpu_id: "0000:99:00.0"` e esse endereço não existe em `/sys/bus/pci/devices`
- **THEN** o monitor `gpu` registra `ERROR` citando o `gpu_id`, publica `use`, `clock`, `temp`, `vram_use` e `vram_shared` em `0` e reporta indisponibilidade, sem interromper o daemon
