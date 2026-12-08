## MODIFIED Requirements

### Requirement: Layouts padrão explícitos com unidades canônicas
Os layouts padrão (`layouts/default_240x320/layout.yml` e `layouts/default_320x240/layout.yml`) e o simulador `scripts/preview_layout.py` SHALL utilizar unidades canônicas no protocolo (`MHz`, `MB`, `°C`, `KB/s`), expressões lineares nos `label` onde a exibição requer outra unidade (`GHz`, `GB`, `MB/s`) e especificação explícita de escala em cada `chart` e `chart_multi`, exibindo em `layouts/default_240x320/layout.yml` os quatro blocos (`CPU`, `GPU`, `FPS` e `NET`) dentro da tela de `240x320`.

#### Scenario: Geração de preview dos layouts padrão com telemetria canônica
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/default_240x320/layout.yml` e `layouts/default_320x240/layout.yml` com telemetria padrão em `MHz`, `MB`, `°C` e `KB/s`
- **THEN** os rótulos exibem os valores convertidos conforme a unidade impressa no layout (`GHz` ou `MHz`, `GB`, `MB/s`), cada bloco CPU/GPU do layout `240x320` utiliza um único widget `chart_multi` com 4 séries e os gráficos refletem corretamente suas faixas configuradas

#### Scenario: Geração de preview do layout vertical com bloco de rede
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/default_240x320/layout.yml` com telemetria canônica incluindo `net_down: 5120` e `net_up: 1024`
- **THEN** o layout vertical renderiza os blocos `CPU`, `GPU`, `FPS` (`72 px`) e `NET` (`58 px`) sem sobreposição entre seções, exibindo `net_chart` com `auto_scale: true` e legendas alinhadas em `"5.0 MB/s"` e `"1.0 MB/s"`
