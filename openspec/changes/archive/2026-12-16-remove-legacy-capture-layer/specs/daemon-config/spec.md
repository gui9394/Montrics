# Spec Delta

## ADDED Requirements

### Requirement: Monitor de frames padrão usa frame_udp

O `default_monitors()` SHALL declarar o monitor `frame` como `{"type": "frame_udp", "port": 9881}`, e `"vulkan_frame"` SHALL NOT estar presente em `SUPPORTED_MONITOR_TYPES` nem possuir alias ou fallback retroativo.

#### Scenario: Primeira execução sem arquivo de configuração

- **WHEN** o daemon inicia sem `~/.config/Montrics/config.yml`
- **THEN** o arquivo criado declara `frame` com `type: frame_udp` e `port: 9881`

#### Scenario: Configuração existente com vulkan_frame é rejeitada

- **WHEN** `config.yml` declara um monitor com `type: vulkan_frame`
- **THEN** o carregamento da configuração rejeita a entrada com `ValueError` indicando tipo não suportado, sem converter ou fazer fallback para `frame_udp`

## MODIFIED Requirements

### Requirement: Persistência de configuração YAML com monitores dinâmicos

O `ConfigManager` SHALL carregar e persistir a configuração em `~/.config/Montrics/config.yml` usando `yaml.safe_load` padrão, estruturada nas seções `device` (`serial_port`, `baud_rate`, `poll_interval`, `layout_file`, `screen_rotation`), `hardware` (`poll_interval`, `stale_timeout`) e `monitors` (mapa onde cada chave é o `id` único do monitor contendo `type` e parâmetros específicos do provedor), criando o arquivo com os monitores padrão (`cpu`, `ram`, `gpu`, `net`, `frame`) caso não exista.

#### Scenario: Primeira execução sem arquivo de configuração

- **WHEN** o daemon inicia e `~/.config/Montrics/config.yml` não existe
- **THEN** o `ConfigManager` cria o diretório pai e grava o arquivo YAML padrão com `device`, `hardware` (`poll_interval: 500`, `stale_timeout: 2000`) e o mapa `monitors` contendo `cpu` (`type: cpu`, `socket_id: 0`), `ram` (`type: memory`), `gpu` (`type: gpu`, `gpu_id: ""`), `net` (`type: network`, `interfaces: []`) e `frame` (`type: frame_udp`, `port: 9881`)

#### Scenario: Falha de leitura ou sintaxe YAML inválida

- **WHEN** `~/.config/Montrics/config.yml` existe mas contém sintaxe YAML inválida ou erro de leitura
- **THEN** o `ConfigManager` registra erro no log e retorna uma instância padrão de `DaemonConfig`

## REMOVED Requirements

### Requirement: Monitor de frames padrão permanece vulkan_frame
**Reason**: A camada antiga `vulkan_layer/` e o provedor `VulkanFrameProvider` foram removidos; `frame_udp` passa a ser o único provedor de frames e o padrão de `default_monitors()`.
**Migration**: Remover `"vulkan_frame"` de `SUPPORTED_MONITOR_TYPES` e atualizar `default_monitors()["frame"]` para `{"type": "frame_udp", "port": 9881}`; configurações antigas que ainda declarem `vulkan_frame` devem ser editadas manualmente para `type: frame_udp`.
