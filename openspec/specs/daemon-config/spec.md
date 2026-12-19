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

### Requirement: Caminho padrão de layout_file sem fallback legado

O `DaemonConfig` e o `SerialDevice` SHALL definir `device-layout/default_320x240/layout.yml` como valor padrão de `device.layout_file` quando o campo estiver ausente ou vazio, e SHALL NOT aplicar fallback automático ou migração para caminhos legados sob `layouts/...`.

#### Scenario: Primeira execução cria configuração com o layout padrão atualizado

- **WHEN** o daemon inicia sem `~/.config/Montrics/config.yml`
- **THEN** o `ConfigManager` grava `device.layout_file` como `"device-layout/default_320x240/layout.yml"`

#### Scenario: Fallback quando layout_file está vazio

- **WHEN** `device.layout_file` está vazio (`""`) na configuração carregada
- **THEN** `SerialDevice` resolve o layout padrão `"device-layout/default_320x240/layout.yml"`

#### Scenario: Configuração existente com caminho legado não sofre fallback

- **WHEN** `~/.config/Montrics/config.yml` define `device.layout_file: "layouts/default_320x240/layout.yml"` e o diretório `layouts/` não existe mais
- **THEN** `SerialDevice` não reescreve nem redireciona automaticamente `"layouts/..."` para `"device-layout/..."`, mantendo falha explícita de arquivo de layout ausente

### Requirement: Resolução de layout_file com til e diretório de configuração do usuário

Ao resolver `device.layout_file`, o `SerialDevice` SHALL expandir `~` para o diretório do usuário e, para caminhos relativos, procurar também em `~/.config/Montrics/` além do diretório de trabalho atual e da raiz do repositório; se não encontrar o arquivo, SHALL registrar erro claro orientando onde obter o `layout.yml` e como configurar `device.layout_file`.

#### Scenario: Caminho com til expandido para o diretório do usuário

- **WHEN** `device.layout_file` está configurado como `"~/layouts/custom/layout.yml"` e o arquivo existe sob `$HOME/layouts/custom/layout.yml`
- **THEN** `SerialDevice.get_layout_payload()` expande `~` e carrega o layout desse caminho

#### Scenario: Caminho relativo resolvido em ~/.config/Montrics/

- **WHEN** `device.layout_file` é um caminho relativo (como `"default_320x240/layout.yml"` ou `"device-layout/default_320x240/layout.yml"`) inexistente no CWD e o arquivo existe sob `~/.config/Montrics/`
- **THEN** `SerialDevice.get_layout_payload()` resolve e carrega o arquivo a partir de `~/.config/Montrics/`

#### Scenario: Layout ausente gera orientação clara no log

- **WHEN** nenhum dos caminhos candidatos contém o `layout.yml` configurado (inclusive quando o pacote instalado não embute `device-layout/`)
- **THEN** `SerialDevice.get_layout_payload()` registra mensagem de erro orientando o usuário a baixar/copiar o layout desejado para `~/.config/Montrics/` (ou outra pasta) e configurar `device.layout_file` em `~/.config/Montrics/config.yml`, retornando layout vazio sem encerrar o daemon
