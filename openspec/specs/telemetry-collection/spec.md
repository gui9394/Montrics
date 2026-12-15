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

### Requirement: Recepção e drenagem de quadros crus via UDP

O provedor `frame_udp` SHALL vincular um socket UDP em `127.0.0.1` na porta configurada (padrão `9881`) e, a cada leitura, SHALL consumir todos os datagramas disponíveis sem bloquear depois do primeiro, aceitando apenas payloads com `pid`, `seq` e `t_ns` inteiros não negativos; datagramas inválidos SHALL ser ignorados sem interromper o provedor.

#### Scenario: Vários datagramas acumulados no socket

- **WHEN** três datagramas válidos estão acumulados no socket antes de uma leitura
- **THEN** o provedor consome os três em uma única leitura e os considera no mesmo cálculo

#### Scenario: Datagrama inválido no meio do fluxo

- **WHEN** chega um datagrama sem `t_ns`, com valor não inteiro ou com JSON malformado entre datagramas válidos
- **THEN** o datagrama inválido é descartado e os datagramas válidos anteriores e posteriores continuam sendo usados

#### Scenario: Payload de outro contrato

- **WHEN** chega um datagrama no formato do payload canônico de sete chaves da camada antiga
- **THEN** o datagrama é ignorado, sem produzir amostra nem derrubar o provedor

#### Scenario: Porta indisponível

- **WHEN** o `bind` na porta configurada falha
- **THEN** o provedor registra `ERROR` identificando a porta, não abre socket e o monitor é reportado indisponível, mantendo o daemon e os demais monitores ativos

### Requirement: Frametime derivado do delta de timestamp

O provedor SHALL derivar o frametime de um quadro como `t_ns[i] - t_ns[i-1]` do mesmo `pid`, somente quando `seq` for exatamente o anterior mais um e o delta for maior que zero e menor ou igual a `250 ms`; o quadro corrente SHALL passar a ser a nova linha de base e o delta descartado SHALL NOT virar amostra.

#### Scenario: Stream contínuo

- **WHEN** chegam quadros com `seq` consecutivo e delta de `16,67 ms`
- **THEN** cada quadro posterior ao primeiro gera uma amostra de frametime de `16,67 ms`

#### Scenario: Perda de datagrama

- **WHEN** o `seq` recebido é maior que o anterior mais um
- **THEN** nenhum frametime é gerado para esse quadro, o quadro passa a ser a linha de base e o próximo delta é medido a partir dele

#### Scenario: Descontinuidade por ociosidade

- **WHEN** o delta entre dois quadros consecutivos do mesmo `pid` é de `400 ms`
- **THEN** esse delta é descartado, não entra em nenhuma janela e o quadro corrente abre nova linha de base

#### Scenario: Taxa baixa porém contínua

- **WHEN** um processo apresenta quadros com delta constante de `200 ms`
- **THEN** os deltas são aceitos como amostras e as janelas refletem a taxa medida

#### Scenario: Quadro fora de ordem ou duplicado

- **WHEN** chega um quadro com `t_ns` menor ou igual ao do último quadro aceito do mesmo `pid`, ou com `seq` repetido
- **THEN** o quadro é ignorado e a linha de base anterior é preservada

#### Scenario: Primeiro quadro de um processo

- **WHEN** chega o primeiro datagrama de um `pid` ainda desconhecido
- **THEN** nenhum frametime é gerado e o quadro fica registrado como linha de base

### Requirement: 1% low em janela de 10 s pela fórmula do MangoHud stable

O provedor SHALL calcular `fps_out_min` sobre as amostras de frametime cujo `t_ns` está na janela `window_ms` (padrão `10000`) encerrada no último `t_ns` recebido do `pid` selecionado, ordenando-as de forma decrescente e publicando `int(1000 / sorted[idx])` com `idx = floor(0.01 * N) - 1`. Sem amostras na janela, ou com `N < 100`, SHALL publicar `0`, sem sentinela `-1`.

#### Scenario: Janela com muitas amostras

- **WHEN** a janela de 10 s contém 1000 amostras de frametime
- **THEN** `fps_out_min` corresponde a `int(1000 / sorted[9])`, o frametime da 10ª maior amostra da janela

#### Scenario: Janela com menos de 100 amostras

- **WHEN** a janela contém 40 amostras
- **THEN** `fps_out_min` é `0`, porque o índice `floor(0.01 * N) - 1` é inválido e o 1% low não é calculado

#### Scenario: Descontinuidade dentro da janela

- **WHEN** um gap de 2 s interrompe o fluxo no meio da janela de 10 s
- **THEN** as amostras anteriores ao gap permanecem na janela e o delta do gap não entra no cálculo

#### Scenario: Janela sem amostras

- **WHEN** não há nenhuma amostra de frametime válida na janela de 10 s
- **THEN** `fps_out_min` é `0`

### Requirement: FPS corrente e frametime em janela de 1 s

O provedor SHALL calcular `fps_out` sobre as amostras de frametime cujo `t_ns` está na janela `fps_window_ms` (padrão `1000`) encerrada no último `t_ns` recebido do `pid` selecionado, como `int(1000 * N / soma_ms + 0.5)`, e SHALL publicar `ft_out` como o último frametime válido da janela, em milissegundos com duas casas decimais.

#### Scenario: Stream estável

- **WHEN** a janela de 1 s contém 60 amostras de `16,67 ms`
- **THEN** `fps_out` é `60` e `ft_out` é `16,67`

#### Scenario: Janela parcial

- **WHEN** a janela de 1 s contém apenas as amostras dos últimos `500 ms`
- **THEN** `fps_out` reflete a taxa medida nessas amostras e não a taxa de uma janela completa

#### Scenario: Janela de FPS vazia

- **WHEN** não há nenhuma amostra de frametime na janela de 1 s do `pid` selecionado
- **THEN** o provedor não publica amostra nesta leitura

### Requirement: Amostra publicada sem Frame Generation

O provedor `frame_udp` SHALL publicar `FrameTelemetry` com `fps_app` igual a `fps_out`, `fps_app_min` igual a `fps_out_min`, `ft_app` igual a `ft_out` e `fg_active` igual a `False`, mantendo as sete chaves e os tipos do schema canônico de frames.

#### Scenario: Amostra de um stream sem Frame Generation

- **WHEN** o provedor publica uma amostra de um stream estável
- **THEN** os campos de app espelham os de saída e `fg_active` é o booleano `False`

#### Scenario: Estado zerado preserva o schema

- **WHEN** o monitor `frame_udp` é consultado antes da primeira amostra ou após expirar por inatividade
- **THEN** o payload contém as sete chaves canônicas com `fps_*` inteiros em `0`, frametimes `0.0` e `fg_active` booleano `False`

### Requirement: Seleção de origem por pid

O provedor SHALL manter estado independente por `pid`; quando `pid` estiver configurado SHALL considerar apenas aquele processo, e quando não estiver SHALL selecionar o `pid` cujo último `t_ns` é o maior entre os que receberam datagramas dentro da janela de FPS. O estado de um `pid` sem datagramas há mais de `window_ms` SHALL ser descartado.

#### Scenario: pid configurado

- **WHEN** o monitor declara `pid: 1234` e chegam datagramas dos processos `1234` e `5678`
- **THEN** apenas as amostras do processo `1234` entram no cálculo publicado

#### Scenario: Dois processos sem filtro

- **WHEN** dois processos emitem datagramas e o mais recente é o de `pid` `5678`
- **THEN** a amostra publicada corresponde ao processo `5678`

#### Scenario: pid configurado ausente

- **WHEN** o monitor declara `pid: 1234` e nenhum datagrama desse processo chega
- **THEN** nenhuma amostra é publicada, mesmo que outros processos emitam datagramas

#### Scenario: Estado de processo encerrado

- **WHEN** um processo para de emitir e o tempo decorrido ultrapassa `window_ms`
- **THEN** o estado acumulado desse `pid` é descartado e deixa de influenciar a seleção de origem

### Requirement: Ausência de quadros e inatividade

O provedor SHALL retornar ausência de amostra quando nenhum datagrama chegar dentro do tempo de espera da leitura ou quando o `pid` selecionado não tiver amostra válida na janela de FPS, deixando o reset por inatividade ao `ComponentMonitor` e sem emitir `WARNING` de monitor travado.

#### Scenario: Jogo pausado

- **WHEN** o jogo para de apresentar quadros por mais de 2 segundos
- **THEN** o provedor deixa de publicar amostras, o monitor é reportado indisponível com o payload canônico zerado e nenhum `WARNING` é registrado

#### Scenario: Retomada após pausa

- **WHEN** o jogo volta a apresentar quadros
- **THEN** o provedor volta a publicar amostras a partir da nova linha de base, sem reaproveitar o intervalo da pausa

### Requirement: Cadência de publicação das amostras

O provedor SHALL publicar no máximo uma amostra a cada `sample_interval_ms` (padrão `500`) enquanto houver quadros, mesmo que cheguem datagramas a cada quadro, e SHALL manter a leitura do socket com espera limitada, sem girar em laço ocupado quando não há datagramas.

#### Scenario: Stream em taxa alta

- **WHEN** um processo apresenta 240 quadros por segundo
- **THEN** o provedor publica cerca de duas amostras por segundo e não recalcula as janelas a cada datagrama

#### Scenario: Socket sem datagramas

- **WHEN** nenhum datagrama chega durante o tempo de espera da leitura
- **THEN** o provedor retorna ausência de amostra e a thread do monitor não permanece em laço ocupado

### Requirement: Registro do tipo frame_udp no HardwareMonitor

O `HardwareMonitor` SHALL construir um `ComponentMonitor` de política de escuta (`idle_timeout` de `2.0` segundos) para cada monitor `type: frame_udp` declarado, e SHALL registrar `ERROR` usando provedor nulo com o schema canônico zerado quando os parâmetros do monitor forem inválidos.

#### Scenario: Monitor frame_udp válido

- **WHEN** `config.yml` declara `frame` com `type: frame_udp` e `port: 9881`
- **THEN** o `HardwareMonitor` cria um monitor de escuta que publica `FrameTelemetry` a partir dos datagramas recebidos

#### Scenario: Parâmetros inválidos

- **WHEN** `config.yml` declara `type: frame_udp` com `port: 0` ou `fps_window_ms` maior que `window_ms`
- **THEN** o builder registra `ERROR` citando o id do monitor e o parâmetro inválido, usa o provedor nulo com o schema canônico zerado e o daemon continua ativo

#### Scenario: Dois monitores frame_udp em portas distintas

- **WHEN** `config.yml` declara dois monitores `frame_udp` com portas diferentes
- **THEN** cada monitor recebe apenas os datagramas da sua porta e publica sua própria amostra
