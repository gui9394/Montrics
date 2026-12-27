## ADDED Requirements

### Requirement: Emissor de quadros no Windows

No Windows, um processo separado do daemon SHALL converter cada quadro exibido pela origem escolhida num datagrama UDP com exatamente as chaves `pid`, `seq` e `t_ns`, inteiros não negativos, em `127.0.0.1` na porta `9881` (ou na porta informada). O `FrameUdpProvider` SHALL permanecer o agregador. Este requisito SHALL NOT alterar o shim Linux.

#### Scenario: PresentMon ausente

- **WHEN** o executável informado não abre
- **THEN** a ponte encerra com erro e o daemon, se estiver no ar, continua sem FPS

### Requirement: Leitura do CSV do PresentMon

A ponte SHALL ler o CSV em UTF-8 ou em UTF-16 com BOM. `seq` SHALL contar, a partir de 1, os quadros exibidos de cada `pid`, emitidos ou não, para que uma pausa na emissão apareça como salto. Quadro não exibido, `t_ns` que não avança e processo do shell (`dwm.exe` incluído) SHALL NOT gerar datagrama. Com processo nomeado, só esse executável SHALL ser emitido.

#### Scenario: CSV v1 sem o desktop e sem quadro descartado

- **WHEN** o CSV traz `dwm.exe` exibido, um quadro `Dropped` e dois quadros exibidos de `game.exe` com `TimeInSeconds` crescente
- **THEN** saem dois datagramas de `game.exe`, com `seq` 1 e 2 e `t_ns` derivado de `TimeInSeconds`

#### Scenario: CSV v2 com filtro de processo

- **WHEN** o CSV v2 mistura `dwm.exe`, um quadro com `DisplayedTime` `NA` e quadros de outro executável, e o filtro é `game.exe`
- **THEN** só os quadros exibidos de `game.exe` com `CPUStartQPC` crescente viram datagramas

#### Scenario: CSV do PresentMon 2.6 com TimeInMs

- **WHEN** o CSV traz `TimeInMs` em vez de `TimeInSeconds`, com `dwm.exe` e dois quadros de um aplicativo
- **THEN** saem dois datagramas do aplicativo, com `t_ns` derivado de `TimeInMs`, e nenhum de `dwm.exe`

#### Scenario: CSV em UTF-16

- **WHEN** o PresentMon escreve o CSV em UTF-16 com BOM e a linha é de um jogo, não do shell
- **THEN** a ponte emite o datagrama desse jogo com `pid`, `seq` e `t_ns`

### Requirement: Origem do FPS no Windows

A ponte SHALL emitir datagramas de um único `pid` por vez. A origem SHALL ser o processo da janela em primeiro plano quando ele exibiu ao menos 4 quadros no último segundo, o mínimo que o daemon mede. Sem origem em foco, SHALL ser o processo com mais quadros no último segundo.

#### Scenario: Jogo em foco com menos FPS que outro processo

- **WHEN** o jogo em foco exibe 60 quadros por segundo e outro processo exibe 144
- **THEN** só os quadros do jogo em foco viram datagramas

#### Scenario: Foco sem quadros

- **WHEN** a janela em foco é o desktop ou um aplicativo com menos de 4 quadros no último segundo, e dois outros processos exibem 30 e 120 quadros por segundo
- **THEN** a origem é o processo de 120

#### Scenario: Aplicativo que desenha em outro processo

- **WHEN** a janela em foco é de um `pid` sem quadros e outro `pid` do mesmo executável exibe quadros
- **THEN** a origem é o `pid` que exibe os quadros

#### Scenario: Troca de foco

- **WHEN** o foco passa de um processo que exibe quadros para outro que também exibe
- **THEN** a origem passa para o novo processo em foco, e a volta posterior ao anterior salta o `seq`

#### Scenario: Taxas parecidas sem foco

- **WHEN** nenhum processo está em foco e dois exibem taxas com menos de 10% de diferença
- **THEN** a origem atual é mantida enquanto tiver ao menos 90% dos quadros do líder

### Requirement: Saída da ponte no Windows

A ponte SHALL escrever na saída de erro, no máximo uma vez por segundo enquanto houver quadros, o executável em foco, a origem escolhida com sua taxa e as taxas de até três outros processos.

#### Scenario: Acompanhar a escolha

- **WHEN** um jogo em foco e outro processo exibem quadros
- **THEN** a linha mostra o jogo como foco e origem, e o outro processo com a sua taxa
