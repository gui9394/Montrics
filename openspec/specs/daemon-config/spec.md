# daemon-config Specification

## Purpose

Gerenciamento da configuração persistida do daemon Montrics em `~/.config/Montrics/config.toml` e conversão de unidades de telemetria antes do envio ao display.

## Requirements

### Requirement: Persistência de configuração YAML com monitores dinâmicos

O `ConfigManager` SHALL carregar e persistir a configuração em `~/.config/Montrics/config.yml` usando `yaml.safe_load` padrão, estruturada nas seções `device` (`serial_port`, `baud_rate`, `poll_interval`, `layout_file`, `screen_rotation`), `hardware` (`poll_interval`, `stale_timeout`) e `monitors` (mapa onde cada chave é o `id` único do monitor contendo `type` e parâmetros específicos do provedor), criando o arquivo com os monitores padrão (`cpu`, `ram`, `gpu`, `net`, `frame`) caso não exista.

#### Scenario: Primeira execução sem arquivo de configuração

- **WHEN** o daemon inicia e `~/.config/Montrics/config.yml` não existe
- **THEN** o `ConfigManager` cria o diretório pai e grava o arquivo YAML padrão com `device`, `hardware` (`poll_interval: 500`, `stale_timeout: 2000`) e o mapa `monitors` contendo `cpu` (`type: cpu`, `socket_id: 0`), `ram` (`type: memory`), `gpu` (`type: gpu`, `gpu_id: ""`), `net` (`type: network`, `interfaces: []`) e `frame` (`type: frame_udp`, `port: 9881`)

#### Scenario: Falha de leitura ou sintaxe YAML inválida

- **WHEN** `~/.config/Montrics/config.yml` existe mas contém sintaxe YAML inválida ou erro de leitura
- **THEN** o `ConfigManager` registra erro no log e retorna uma instância padrão de `DaemonConfig`

### Requirement: Validação de identificadores de monitores

O `ConfigManager` SHALL validar as chaves declaradas em `monitors`, exigindo que cada `id` corresponda ao padrão `[A-Za-z_][A-Za-z0-9_]*` (sem ponto `.`), seja diferente das palavras reservadas `"type"` e `"_status"` e possua um `type` de monitor válido e registrado.

#### Scenario: Identificador inválido ou reservado em monitors

- **WHEN** `config.yml` declara um monitor com chave `"gpu.0"`, `"type"` ou `"_status"`
- **THEN** o carregamento da configuração rejeita a entrada inválida com erro explícito sem iniciar um monitor com chave ambígua ou colidente com o envelope do protocolo

#### Scenario: Colisão com a chave de disponibilidade do pacote data

- **WHEN** `config.yml` declara um monitor com o id `"_status"`
- **THEN** a inicialização falha com `ValueError` citando o id reservado, antes de qualquer thread de coleta iniciar, sem gerar pacote com id ambíguo

### Requirement: Tipo de monitor frame_udp

A validação do mapa `monitors` SHALL aceitar `type: frame_udp` como tipo suportado, preservando os parâmetros declarados (`port`, `pid`, `window_ms`, `fps_window_ms` e `sample_interval_ms`) para que sejam resolvidos na construção do monitor; a faixa dos valores SHALL ser verificada na construção do monitor, sem impedir o carregamento da configuração.

#### Scenario: Monitor frame_udp declarado

- **WHEN** `config.yml` declara `frame: {type: frame_udp, port: 9881, window_ms: 10000, fps_window_ms: 1000}`
- **THEN** o carregamento da configuração aceita a entrada e preserva os parâmetros declarados

#### Scenario: Parâmetros fora da faixa

- **WHEN** `config.yml` declara `type: frame_udp` com `port: 0` ou `window_ms: -1`
- **THEN** o carregamento da configuração conclui sem erro e a faixa inválida é rejeitada na construção do monitor, com `ERROR` e provedor nulo

#### Scenario: Monitor frame_udp sem parâmetros opcionais

- **WHEN** `config.yml` declara apenas `frame: {type: frame_udp}`
- **THEN** o carregamento da configuração aceita a entrada e o monitor usa a porta `9881`, `window_ms` `10000` e `fps_window_ms` `1000`

#### Scenario: Tipo desconhecido continua rejeitado

- **WHEN** `config.yml` declara um monitor com `type: frame_udp_v2`
- **THEN** o carregamento da configuração rejeita a entrada com erro explícito, como faz com qualquer tipo não suportado

### Requirement: Monitor de frames padrão usa frame_udp

O `default_monitors()` SHALL declarar o monitor `frame` como `{"type": "frame_udp", "port": 9881}`, e `"vulkan_frame"` SHALL NOT estar presente em `SUPPORTED_MONITOR_TYPES` nem possuir alias ou fallback retroativo.

#### Scenario: Primeira execução sem arquivo de configuração

- **WHEN** o daemon inicia sem `~/.config/Montrics/config.yml`
- **THEN** o arquivo criado declara `frame` com `type: frame_udp` e `port: 9881`

#### Scenario: Configuração existente com vulkan_frame é rejeitada

- **WHEN** `config.yml` declara um monitor com `type: vulkan_frame`
- **THEN** o carregamento da configuração rejeita a entrada com `ValueError` indicando tipo não suportado, sem converter ou fazer fallback para `frame_udp`
