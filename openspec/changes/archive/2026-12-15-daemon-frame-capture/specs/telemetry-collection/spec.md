# Spec Delta

## ADDED Requirements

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
