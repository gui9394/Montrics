# Spec Delta

## MODIFIED Requirements

### Requirement: Layouts padrão explícitos com unidades canônicas
Os layouts padrão (`device-layout/default_240x320/layout.yml`, `device-layout/default_320x240/layout.yml`, `device-layout/grid_320x240/layout.yml`), `scripts/preview_layout.py` e `scripts/test_sender.py` SHALL usar o schema aninhado (`cpu.*`, `ram.*`, `gpu.*`, `net.*`, `frame.*`) com unidades canônicas (`MHz`, `MB`, `°C`, `KB/s`), somar `gpu.vram_use + gpu.vram_shared`, usar conversões lineares nos `label` e manter os PNGs de prévia atualizados.

#### Scenario: Geração de preview dos layouts padrão com telemetria canônica
- **WHEN** `scripts/preview_layout.py` renderiza `device-layout/default_240x320/layout.yml` e `device-layout/default_320x240/layout.yml` com telemetria aninhada padrão em `MHz`, `MB`, `°C` e `KB/s`
- **THEN** os rótulos exibem os valores convertidos conforme a unidade impressa no layout (`GHz` ou `MHz`, `GB`, `MB/s`), cada bloco CPU/GPU do layout `240x320` utiliza um único widget `chart_multi` com 4 séries e os gráficos refletem corretamente suas faixas configuradas

#### Scenario: Geração de preview do layout vertical com bloco de rede
- **WHEN** `scripts/preview_layout.py` renderiza `device-layout/default_240x320/layout.yml` com telemetria aninhada incluindo `net.down: 5120` e `net.up: 1024`
- **THEN** o layout vertical renderiza os blocos `CPU`, `GPU`, `FPS` (`72 px`) e `NET` (`58 px`) sem sobreposição entre seções, exibindo `net_chart` com `auto_scale: true` e legendas alinhadas em `"5.0 MB/s"` e `"1.0 MB/s"`

#### Scenario: Preservação da VRAM agregada nos layouts existentes
- **WHEN** `device-layout/default_240x320/layout.yml`, `device-layout/default_320x240/layout.yml` e `device-layout/grid_320x240/layout.yml` exibem VRAM total e recebem `gpu.vram_use: 4096` e `gpu.vram_shared: 1024`
- **THEN** seus rótulos e gráficos de VRAM avaliam `gpu.vram_use + gpu.vram_shared` (convertido com `/ 1024` quando exibido em `GB`), exibindo `"5.0"` GB enquanto cada pasta de layout possui suas prévias PNG atualizadas

### Requirement: Layout grid_320x240 em grade 2x2
O repositório SHALL disponibilizar o layout autocontido `device-layout/grid_320x240/layout.yml` em grade `2x2` para `320x240`, exibindo gráficos e legendas de `CPU` (`chart_multi`), `GPU` (`chart_multi`), `FPS` (`chart`) e `NET` (`chart` com duas linhas para Download e Upload) com referências aninhadas (`cpu.*`, `ram.*`, `gpu.*`, `frame.*`, `net.*`), sem alterar `default_320x240` nem `default_240x320`.

#### Scenario: Carregamento e prévia visual de grid_320x240
- **WHEN** `scripts/preview_layout.py` renderiza `device-layout/grid_320x240/layout.yml` com telemetria canônica aninhada e `SerialDevice.get_layout_payload()` gera o frame de configuração
- **THEN** os 4 quadrantes (`CPU`, `GPU`, `FPS` e `NET`) são renderizados sem sobreposição entre gráficos ou rótulos, com as conversões lineares aplicadas na exibição (`GHz`, `GB`, `MB/s`), duas linhas no bloco `NET` e payload compatível com o limite de `49152` bytes do firmware

### Requirement: Layout grid_6_320x240 em grade 2x3
O repositório SHALL disponibilizar o layout autocontido `device-layout/grid_6_320x240/layout.yml` (com suas fontes em `device-layout/grid_6_320x240/fonts/` e previews PNG na mesma pasta) em grade `2 x 3` para `320x240`, exibindo `CPU` e `GPU` com `chart_multi`, `RAM GB`, `VRAM GB`, `NET Mbps` e `FPS` com `chart` em eixo compartilhado usando chaves aninhadas (`cpu.*`, `ram.*`, `gpu.*`, `net.*`, `frame.*`) e convertendo `net.down` e `net.up` (`KB/s`) para `Mbps` (`* 0.008192`).

#### Scenario: Carregamento e prévia visual de grid_6_320x240
- **WHEN** `scripts/preview_layout.py` renderiza `device-layout/grid_6_320x240/layout.yml` com telemetria canônica aninhada (`ram.use`, `ram.swap`, `gpu.vram_use`, `gpu.vram_shared`, `cpu.*`, `gpu.*`, `net.*`, `frame.fps_out*`) e `SerialDevice.get_layout_payload()` gera o payload
- **THEN** os 6 blocos (`CPU`, `RAM GB`, `NET Mbps`, `GPU`, `VRAM GB`, `FPS`) são exibidos em duas colunas alinhadas com títulos acima de gráficos uniformes (`40 px`) sem sobreposição e legendas `Now`/`Swp`, `Now`/`Shr`, `Dn`/`Up` (em `Mbps`, ex.: `41.9 Dn` e `8.4 Up`) e `Now`/`Min`, gerando previews dentro de `device-layout/grid_6_320x240/` com frame serializado dentro de `49152` bytes, mantendo os layouts anteriores inalterados em `MB/s`
