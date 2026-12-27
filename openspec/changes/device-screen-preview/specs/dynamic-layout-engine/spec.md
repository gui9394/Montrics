## ADDED Requirements

### Requirement: Display no console

O repositório SHALL oferecer `python -m montrics_daemon.preview`, que escreve no console os blocos de CPU, RAM, GPU e FPS do pacote `data` desta máquina, com `cpu.name` e `gpu.name`. O comando SHALL NOT gerar PNG, abrir janela nem abrir a porta serial.

#### Scenario: Nomes da máquina no console

- **WHEN** o pacote traz `cpu.name` `Intel Core i5-10400F` e `gpu.name` `NVIDIA RTX 3060`
- **THEN** o console mostra esses dois nomes e não mostra um modelo fixo de outro computador

### Requirement: FPS no console

Um monitor `frame_udp` SHALL usar `FrameUdpProvider` na porta do config, e o último FPS SHALL permanecer até `stale_timeout`. No Windows, com o PresentMon instalado, o comando SHALL iniciar a ponte e encerrá-la ao sair. No Linux ele SHALL só escutar a porta.

#### Scenario: Jogo com PresentMon

- **WHEN** o PresentMon está no caminho local e um processo de jogo envia quadros para a porta do config
- **THEN** o console mostra `fps_out` maior que zero e encerra o PresentMon quando o comando termina

#### Scenario: Console no Linux

- **WHEN** o comando roda no Linux
- **THEN** nenhum PresentMon é iniciado e o console não fala dele

### Requirement: Aviso de PresentMon no Windows

No Windows, sem o executável o console SHALL dizer que o PresentMon está ausente, e quando o Windows recusar a sessão SHALL dizer que falta administrador. O FPS SHALL permanecer `0`.

#### Scenario: PresentMon ausente

- **WHEN** nenhum executável do PresentMon é encontrado
- **THEN** o console mantém o FPS em `0` e escreve que o PresentMon está ausente

#### Scenario: PresentMon sem administrador

- **WHEN** o PresentMon inicia e o Windows recusa a sessão de rastreio
- **THEN** o console mantém o FPS em `0` e escreve que o PresentMon precisa de administrador

### Requirement: Subtítulo de equipamento no layout 320x240

`device-layout/default_320x240/layout.yml` SHALL bindar o subtítulo da CPU a `cpu.name` e o da GPU a `gpu.name`. O arquivo SHALL NOT conter um modelo de CPU ou GPU em `text:`.

#### Scenario: Layout sem placa fixa

- **WHEN** o layout padrão 320x240 é carregado
- **THEN** os subtítulos usam `value: cpu.name` e `value: gpu.name`
