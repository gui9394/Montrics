## MODIFIED Requirements

### Requirement: Persistência de configuração YAML com monitores dinâmicos

O `ConfigManager` SHALL carregar e persistir o YAML do host com `yaml.safe_load`, nas seções `device`, `hardware` e `monitors` (mapa do `id` do monitor para `type` e parâmetros), criando o arquivo com os monitores `cpu`, `ram`, `gpu`, `net` e `frame` caso não exista.

#### Scenario: Primeira execução sem arquivo de configuração

- **WHEN** o daemon inicia no Linux sem `XDG_CONFIG_HOME` e `~/.config/Montrics/config.yml` não existe
- **THEN** o `ConfigManager` cria o diretório pai e grava o arquivo YAML padrão com `device`, `hardware` (`poll_interval: 500`, `stale_timeout: 2000`) e o mapa `monitors` contendo `cpu` (`type: cpu`, `socket_id: 0`), `ram` (`type: memory`), `gpu` (`type: gpu`, `gpu_id: ""`), `net` (`type: network`, `interfaces: []`) e `frame` (`type: frame_udp`, `port: 9881`)

#### Scenario: Falha de leitura ou sintaxe YAML inválida

- **WHEN** o `config.yml` do host existe mas contém sintaxe YAML inválida ou erro de leitura
- **THEN** o `ConfigManager` registra erro no log e retorna uma instância padrão de `DaemonConfig`

### Requirement: Resolução de layout_file com til e diretório de configuração do usuário

Ao resolver `device.layout_file`, o `SerialDevice` SHALL expandir `~` e, para caminhos relativos, procurar no CWD, no diretório do `config.yml` do host e na raiz do repositório. Sem o arquivo, SHALL registrar erro orientando onde obter o `layout.yml`.

#### Scenario: Caminho com til expandido para o diretório do usuário

- **WHEN** `device.layout_file` está configurado como `"~/layouts/custom/layout.yml"` e o arquivo existe sob o home do usuário em `layouts/custom/layout.yml`
- **THEN** `SerialDevice.get_layout_payload()` expande `~` e carrega o layout desse caminho

#### Scenario: Caminho relativo resolvido em ~/.config/Montrics/

- **WHEN** `device.layout_file` é um caminho relativo inexistente no CWD e o arquivo existe no diretório do `config.yml` do host
- **THEN** `SerialDevice.get_layout_payload()` carrega o arquivo a partir desse diretório

#### Scenario: Layout ausente gera orientação clara no log

- **WHEN** nenhum dos caminhos candidatos contém o `layout.yml` configurado (inclusive quando o pacote instalado não embute `device-layout/`)
- **THEN** `SerialDevice.get_layout_payload()` registra mensagem de erro orientando o usuário a copiar o layout e configurar `device.layout_file`, retornando layout vazio sem encerrar o daemon

## ADDED Requirements

### Requirement: Caminho do config por host

O caminho SHALL ser `MONTRICS_CONFIG` quando não vazio; senão `%APPDATA%\Montrics\config.yml` no Windows e, no Linux, `$XDG_CONFIG_HOME/Montrics/config.yml` ou `~/.config/Montrics/config.yml`. Um config existente em `~/.config` SHALL continuar valendo enquanto não houver outro em `XDG_CONFIG_HOME`.

#### Scenario: Windows usa APPDATA

- **WHEN** o daemon inicia no Windows sem `MONTRICS_CONFIG` e o arquivo ainda não existe
- **THEN** o arquivo padrão é criado em `%APPDATA%\Montrics\config.yml`

#### Scenario: Instalação existente com XDG_CONFIG_HOME definido

- **WHEN** o Linux define `XDG_CONFIG_HOME`, não há config lá e existe `~/.config/Montrics/config.yml`
- **THEN** o daemon lê o arquivo de `~/.config`
