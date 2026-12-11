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

### Requirement: Composição dinâmica do payload por registro de monitores

O `HardwareMonitor` SHALL instanciar dinamicamente os slots de monitores a partir do mapa `monitors` de `DaemonConfig` via registro por `type` e agregar suas contribuições em um dicionário indexado pelo `id` de cada monitor.

#### Scenario: Múltiplas instâncias do mesmo tipo com IDs distintos

- **WHEN** `config.yml` declara `gpu0` (`type: gpu`, `gpu_id: "0000:03:00.0"`) e `gpu1` (`type: gpu`, `gpu_id: "0000:0c:00.0"`)
- **THEN** `HardwareMonitor.get_telemetry()` retorna um dicionário contendo simultaneamente as chaves `"gpu0"` e `"gpu1"` com suas respectivas métricas isoladas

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

## REMOVED Requirements

### Requirement: Descoberta e coleta de GPU AMD no Linux

**Reason**: O `gpu_id` é fixo no config; enumerar GPUs, detectar vendor, escolher a única GPU e consultar `lspci` não tem mais consumidor.

**Migration**: Configure `gpu_id` com o endereço PCI (`DDDD:BB:DD.F`) e use `type: gpu`. A factory resolve `/sys/bus/pci/devices/<gpu_id>`, lê o vendor e instancia a implementação disponível; id vazio publica zeros, id ou fabricante sem implementação falham com `ValueError`.

## ADDED Requirements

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

### Requirement: gpu_id inválido falha na construção

Quando `gpu_id` tiver formato inválido ou não corresponder a um dispositivo PCI existente, a construção do monitor `gpu` SHALL falhar com `ValueError`, sem iniciar o monitor com métricas zeradas.

#### Scenario: PCI ID inexistente

- **WHEN** `config.yml` declara `gpu_id: "0000:99:00.0"` e esse endereço não existe em `/sys/bus/pci/devices`
- **THEN** a inicialização do monitor `gpu` falha com `ValueError` e o erro identifica o `gpu_id`

### Requirement: Fabricante de GPU sem implementação

Quando o arquivo `vendor` do dispositivo não corresponder a uma implementação registrada, a construção do monitor `gpu` SHALL falhar com `ValueError`, identificando o fabricante e o `gpu_id`, sem iniciar o monitor com zeros.

#### Scenario: GPU NVIDIA sem implementação

- **WHEN** `gpu_id` aponta para um dispositivo com `vendor` `0x10de` e não há implementação NVIDIA registrada
- **THEN** a inicialização do monitor `gpu` falha com `ValueError` e o erro identifica o vendor e o `gpu_id`
