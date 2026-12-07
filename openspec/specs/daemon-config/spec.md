# daemon-config Specification

## Purpose

Gerenciamento da configuração persistida do daemon Montrics em `~/.config/Montrics/config.toml` e conversão de unidades de telemetria antes do envio ao display.

## Requirements

### Requirement: Persistência de configuração TOML
O `ConfigManager` SHALL carregar a configuração a partir de `~/.config/Montrics/config.toml` e criar o arquivo com valores padrão de `DaemonConfig` caso não exista.

#### Scenario: Primeira execução sem arquivo de configuração
- **WHEN** o daemon inicia e `~/.config/Montrics/config.toml` não existe
- **THEN** o `ConfigManager` cria o diretório pai e grava os campos padrão (`device_baud_rate = 460800`, `layout_file = "layouts/default_320x240/layout.yml"`, `temp_unit = "C"`, `mem_unit = "GB"`, `freq_unit = "MHz"`, `device_poll_interval = 1000`, `hardware_poll_interval = 500`, `screen_rotation = ""`)

#### Scenario: Falha de leitura ou sintaxe inválida
- **WHEN** o arquivo TOML existe mas falha ao ser lido ou analisado
- **THEN** o `ConfigManager` registra erro no log e retorna uma instância padrão de `DaemonConfig`

### Requirement: Conversão configurável de unidades
O serviço SHALL converter temperatura (`C`/`°C`, `F`/`°F`, `K`), memória (`GB`, `MB`) e frequência (`MHz`, `GHz`) de acordo com `DaemonConfig` ao montar o pacote `data`.

#### Scenario: Conversão de unidades configuradas
- **WHEN** `temp_unit = "F"`, `mem_unit = "MB"` e `freq_unit = "GHz"` estão configurados
- **THEN** o payload `data` enviado ao display contém valores convertidos para Fahrenheit (inteiro arredondado), Megabytes (1 casa decimal) e Gigahertz (2 casas decimais)

### Requirement: Seleção configurável da fonte de telemetria de quadros
O sistema SHALL suportar a configuração `frame_source` em `config.toml` aceitando os valores `"vulkan"` (padrão) e `"mangohud"`.

#### Scenario: Uso de valor padrão quando `frame_source` está ausente
- **WHEN** `config.toml` não define `frame_source`
- **THEN** o daemon assume `frame_source = "vulkan"`

#### Scenario: Seleção explícita de MangoHud
- **WHEN** `config.toml` define `frame_source = "mangohud"`
- **THEN** o daemon carrega a configuração preservando `"mangohud"` como fonte ativa de quadros
