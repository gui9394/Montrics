# Spec Delta

## ADDED Requirements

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

### Requirement: Monitor de frames padrão permanece vulkan_frame

O `default_monitors()` SHALL continuar declarando o monitor `frame` como `{"type": "vulkan_frame", "port": 9881}` e SHALL NOT adicionar um monitor `frame_udp` por padrão; `vulkan_frame` SHALL continuar sendo um tipo suportado.

#### Scenario: Primeira execução sem arquivo de configuração

- **WHEN** o daemon inicia sem `~/.config/Montrics/config.yml`
- **THEN** o arquivo criado declara `frame` com `type: vulkan_frame` e `port: 9881`, sem nenhum monitor `frame_udp`

#### Scenario: Configuração existente com vulkan_frame

- **WHEN** `config.yml` declara `frame` com `type: vulkan_frame`
- **THEN** o carregamento continua aceitando a entrada e o monitor é construído como antes desta mudança
