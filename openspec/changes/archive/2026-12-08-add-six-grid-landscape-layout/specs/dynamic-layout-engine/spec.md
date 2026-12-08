## MODIFIED Requirements

### Requirement: Renderização de widgets e expressões lógicas no firmware
O firmware SHALL construir widgets `label`, `image`, `chart`, `chart_multi`, `box`/`dot`/`rect` e `bar` a partir do payload `layout_config`, atualizar visibilidade (`condition`) por expressões lógicas (`!`, `>`, `<`, `>=`, `<=`, truthy) e avaliar o campo `value` suportando chaves diretas, expressões lógicas, expressões lineares simples e adição/subtração entre duas chaves (`(chaveA + chaveB) [*|/ fator] [+|- offset]` ou `chaveA + chaveB`) em `label`, `chart` e `chart_multi`.

#### Scenario: Ocultação condicional de série de gráfico e widget
- **WHEN** um widget ou série de `chart`/`chart_multi` define `condition: "fg_active"` e o pacote `data` traz `fg_active: false`
- **THEN** o firmware oculta o widget ou a série correspondente no gráfico LVGL sem apagar o histórico das demais séries

#### Scenario: Conversão aritmética linear apenas na exibição de labels
- **WHEN** um widget `label` define `value: "cpu_clock / 1000"` com `format: "%.2f"` e outro define `value: "cpu_temp * 1.8 + 32"` com `format: "%.0f"`, e o pacote `data` traz `cpu_clock: 4250` e `cpu_temp: 60`
- **THEN** o motor de UI exibe `"4.25"` e `"140"`, respectivamente, mantendo os valores brutos do protocolo intactos para os demais widgets

#### Scenario: Soma de duas chaves e conversão linear na exibição e em gráficos
- **WHEN** um `label` define `value: "(vram_use + vram_shared) / 1024"` com `format: "%.1f"` e uma série de gráfico define `value: "vram_use + vram_shared"`, e o pacote `data` traz `vram_use: 4096` e `vram_shared: 1024`
- **THEN** o firmware e `scripts/preview_layout.py` exibem `"5.0"` no rótulo e plotam `5120` na série correspondente

### Requirement: Layouts padrão explícitos com unidades canônicas
Os layouts padrão (`layouts/default_240x320/layout.yml`, `layouts/default_320x240/layout.yml` e `layouts/grid_320x240/layout.yml`) e o simulador `scripts/preview_layout.py` SHALL utilizar unidades canônicas no protocolo (`MHz`, `MB`, `°C`, `KB/s`), somar `vram_use + vram_shared` na exibição dos layouts onde a VRAM é apresentada agregada e manter as imagens PNG de prévia geradas dentro da pasta de cada layout.

#### Scenario: Geração de preview dos layouts padrão com telemetria canônica
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/default_240x320/layout.yml` e `layouts/default_320x240/layout.yml` com telemetria padrão em `MHz`, `MB` e `°C`
- **THEN** os rótulos exibem os valores convertidos conforme a unidade impressa no layout (`GHz` ou `MHz`, `GB`), cada bloco CPU/GPU do layout `240x320` utiliza um único widget `chart_multi` com 4 séries e os gráficos refletem corretamente suas faixas configuradas

#### Scenario: Preservação da VRAM agregada nos layouts existentes
- **WHEN** `layouts/default_240x320/layout.yml`, `layouts/default_320x240/layout.yml` e `layouts/grid_320x240/layout.yml` exibem VRAM total e recebem `vram_use: 4096` e `vram_shared: 1024`
- **THEN** seus rótulos e gráficos de VRAM avaliam `vram_use + vram_shared` (convertido com `/ 1024` quando exibido em `GB`), exibindo `"5.0"` GB enquanto cada pasta de layout possui suas prévias PNG atualizadas

## ADDED Requirements

### Requirement: Layout grid_6_320x240 em grade 2x3
O repositório SHALL disponibilizar o layout autocontido `layouts/grid_6_320x240/layout.yml` (com suas fontes em `layouts/grid_6_320x240/fonts/` e previews PNG na mesma pasta) em grade `2 x 3` para `320x240`, exibindo `CPU` e `GPU` com `chart_multi`, `RAM GB`, `VRAM GB`, `NET Mbps` e `FPS` com `chart` em eixo compartilhado, convertendo `net_down` e `net_up` (`KB/s`) para `Mbps` fixo na exibição (`* 0.008192`).

#### Scenario: Carregamento e prévia visual de grid_6_320x240
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/grid_6_320x240/layout.yml` com telemetria canônica (`ram_use`, `ram_swap`, `vram_use`, `vram_shared`, `cpu_*`, `gpu_*`, `net_*`, `fps_out*`) e `SerialDevice.get_layout_payload()` gera o payload
- **THEN** os 6 blocos (`CPU`, `RAM GB`, `NET Mbps`, `GPU`, `VRAM GB`, `FPS`) são exibidos em duas colunas alinhadas com títulos acima de gráficos uniformes (`40 px`) sem sobreposição e legendas `Now`/`Swp`, `Now`/`Shr`, `Dn`/`Up` (em `Mbps`, ex.: `41.9 Dn` e `8.4 Up`) e `Now`/`Min`, gerando previews dentro de `layouts/grid_6_320x240/` com frame serializado dentro de `49152` bytes, mantendo os layouts anteriores inalterados em `MB/s`
