## REMOVED Requirements

### Requirement: Persistência de configuração TOML
**Reason**: Substituída por configuração em YAML (`~/.config/Montrics/config.yml`) alinhada aos layouts e com mapa dinâmico de monitores (`monitors:`).
**Migration**: Troca direta sem migração automática de `config.toml`; na ausência de `config.yml`, o daemon cria o arquivo padrão equivalente.

## ADDED Requirements

### Requirement: Persistência de configuração YAML com monitores dinâmicos
O `ConfigManager` SHALL carregar e persistir a configuração em `~/.config/Montrics/config.yml` usando `yaml.safe_load` padrão, estruturada nas seções `device` (`serial_port`, `baud_rate`, `poll_interval`, `layout_file`, `screen_rotation`), `hardware` (`poll_interval`, `stale_timeout`) e `monitors` (mapa onde cada chave é o `id` único do monitor contendo `type` e parâmetros específicos do provedor), criando o arquivo com os monitores padrão (`cpu`, `ram`, `gpu`, `net`, `frame`) caso não exista.

#### Scenario: Primeira execução sem arquivo de configuração
- **WHEN** o daemon inicia e `~/.config/Montrics/config.yml` não existe
- **THEN** o `ConfigManager` cria o diretório pai e grava o arquivo YAML padrão com `device`, `hardware` (`poll_interval: 500`, `stale_timeout: 2000`) e o mapa `monitors` contendo `cpu` (`type: cpu`, `socket_id: 0`), `ram` (`type: memory`), `gpu` (`type: amd_gpu`, `gpu_id: ""`), `net` (`type: net`, `interfaces: []`) e `frame` (`type: vulkan_frame`, `port: 9881`)

#### Scenario: Falha de leitura ou sintaxe YAML inválida
- **WHEN** `~/.config/Montrics/config.yml` existe mas contém sintaxe YAML inválida ou erro de leitura
- **THEN** o `ConfigManager` registra erro no log e retorna uma instância padrão de `DaemonConfig`

### Requirement: Validação de identificadores de monitores
O `ConfigManager` SHALL validar as chaves declaradas em `monitors`, exigindo que cada `id` corresponda ao padrão `[A-Za-z_][A-Za-z0-9_]*` (sem ponto `.`), seja diferente da palavra reservada `"type"` e possua um `type` de monitor válido e registrado.

#### Scenario: Identificador inválido ou reservado em monitors
- **WHEN** `config.yml` declara um monitor com chave `"gpu.0"` ou `"type"`
- **THEN** o carregamento da configuração rejeita a entrada inválida com erro explícito sem iniciar um monitor com chave ambígua ou colidente com o envelope do protocolo
