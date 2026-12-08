## MODIFIED Requirements

### Requirement: Persistência de configuração TOML
O `ConfigManager` SHALL carregar a configuração a partir de `~/.config/Montrics/config.toml`, ignorar chaves legadas desconhecidas (incluindo `temp_unit`, `mem_unit` e `freq_unit`) e criar o arquivo com os valores padrão atuais de `DaemonConfig` caso não exista.

#### Scenario: Primeira execução sem arquivo de configuração
- **WHEN** o daemon inicia e `~/.config/Montrics/config.toml` não existe
- **THEN** o `ConfigManager` cria o diretório pai e grava os campos padrão (`gpu_id = ""`, `device_serial_port = ""`, `device_baud_rate = 460800`, `layout_file = "layouts/default_320x240/layout.yml"`, `device_poll_interval = 1000`, `hardware_poll_interval = 500`, `screen_rotation = ""`) sem emitir `temp_unit`, `mem_unit` ou `freq_unit`

#### Scenario: Carregamento de arquivo legado com opções de unidade
- **WHEN** `~/.config/Montrics/config.toml` contém chaves removidas como `temp_unit = "F"`, `mem_unit = "MB"` ou `freq_unit = "GHz"`
- **THEN** o `ConfigManager` ignora essas chaves sem erro e carrega normalmente os campos válidos de `DaemonConfig`

#### Scenario: Falha de leitura ou sintaxe inválida
- **WHEN** o arquivo TOML existe mas falha ao ser lido ou analisado
- **THEN** o `ConfigManager` registra erro no log e retorna uma instância padrão de `DaemonConfig`

## REMOVED Requirements

### Requirement: Conversão configurável de unidades
**Reason**: A responsabilidade de converter e formatar unidades de exibição (`GHz`/`MHz`, `GB`/`MB`, `°C`/`°F`/`K`) passa para o `layout.yml` no motor de renderização, enquanto o daemon passa a emitir exclusivamente unidades canônicas inteiras no protocolo serial.
**Migration**: Remover `temp_unit`, `mem_unit` e `freq_unit` de configurações novas e testes; layouts customizados que desejem exibir unidades convertidas devem usar expressões lineares no campo `value` do `layout.yml` (ex.: `"cpu_clock / 1000"`, `"ram_use / 1024"`, `"cpu_temp * 1.8 + 32"`).
