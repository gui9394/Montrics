# daemon-config Specification

## Purpose

Gerenciamento da configuração persistida do daemon Montrics em `~/.config/Montrics/config.toml` e conversão de unidades de telemetria antes do envio ao display.

## Requirements

### Requirement: Persistência de configuração YAML com monitores dinâmicos

O `ConfigManager` SHALL carregar e persistir a configuração em `~/.config/Montrics/config.yml` usando `yaml.safe_load` padrão, estruturada nas seções `device` (`serial_port`, `baud_rate`, `poll_interval`, `layout_file`, `screen_rotation`), `hardware` (`poll_interval`, `stale_timeout`) e `monitors` (mapa onde cada chave é o `id` único do monitor contendo `type` e parâmetros específicos do provedor), criando o arquivo com os monitores padrão (`cpu`, `ram`, `gpu`, `net`, `frame`) caso não exista.

#### Scenario: Primeira execução sem arquivo de configuração

- **WHEN** o daemon inicia e `~/.config/Montrics/config.yml` não existe
- **THEN** o `ConfigManager` cria o diretório pai e grava o arquivo YAML padrão com `device`, `hardware` (`poll_interval: 500`, `stale_timeout: 2000`) e o mapa `monitors` contendo `cpu` (`type: cpu`, `socket_id: 0`), `ram` (`type: memory`), `gpu` (`type: gpu`, `gpu_id: ""`), `net` (`type: network`, `interfaces: []`) e `frame` (`type: vulkan_frame`, `port: 9881`)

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
