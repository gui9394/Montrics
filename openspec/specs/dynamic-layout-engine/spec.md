# dynamic-layout-engine Specification

## Purpose

Motor declarativo de interface baseado em arquivos YAML (`layout.yml`), conversão de fontes TTF/OTF e ícones no host e renderização/atualização condicional em LVGL 8.4 no ESP32.

## Requirements

### Requirement: Pipeline de fontes e ícones no host
O daemon SHALL resolver caminhos de imagens e fontes relativos ao diretório do `layout.yml`, convertendo ícones para buffers LVGL (`ALPHA_8BIT` ou `TRUE_COLOR`) e rasterizando fontes TTF/OTF conforme `size`, `bpp` e `charset`.

#### Scenario: Carregamento de layout padrão ou customizado
- **WHEN** `SerialDevice.get_layout_payload()` carrega um `layout.yml` válido
- **THEN** o dicionário resultante inclui `type = "layout_config"`, binários processados em `fonts` e `widgets` prontos para envio em MessagePack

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

### Requirement: Escala compartilhada em chart e escala independente por série em chart_multi
O motor de renderização SHALL aplicar `auto_scale`, `y_min` e `y_max` de forma compartilhada em `type: chart` e de forma independente por série em `type: chart_multi` (sem escala global no widget). Em ambos os tipos, a plotagem SHALL usar ponto flutuante normalizado para `[0..1000]`, sem piso mínimo artificial (`144`/`60`) quando `auto_scale` estiver ativo, recalculando os pontos visíveis ao mudar os limites.

#### Scenario: Gráfico chart com séries comparáveis em autoescala real
- **WHEN** um widget `type: chart` define `auto_scale: true` e `y_min: 0` (sem `y_max`) com séries `fps_out` e `fps_out_min` recebendo valores até `45`
- **THEN** ambas as séries compartilham o mesmo teto dinâmico ajustado aos dados observados (abaixo de `60` e `144`), mantendo proporção visual entre si sem achatamento no fundo do gráfico

#### Scenario: Gráfico chart_multi com métricas de grandezas distintas no mesmo bloco
- **WHEN** um widget `type: chart_multi` define séries `cpu_use` (`auto_scale: false`, `y_min: 0`, `y_max: 100`), `cpu_clock` (`auto_scale: false`, `y_min: 0`, `y_max: 6000`) e `ram_use` (`auto_scale: true`, `y_min: 0`)
- **THEN** cada série normaliza seu traçado no mesmo widget LVGL usando exclusivamente sua própria faixa `[y_min, y_max]` ou sua própria autoescala, sem interferir nas demais séries

#### Scenario: Série de frametime ou métrica decimal sem truncamento
- **WHEN** uma série recebe valores em ponto flutuante (ex.: `ft_out` variando entre `6.8` e `16.7`) com `auto_scale: true`
- **THEN** a normalização preserva a variação fracionária na curva plotada e recalcula os pontos históricos existentes caso o intervalo dinâmico se expanda

### Requirement: Layouts padrão explícitos com unidades canônicas
Os layouts padrão (`layouts/default_240x320/layout.yml`, `layouts/default_320x240/layout.yml` e `layouts/grid_320x240/layout.yml`) e `scripts/preview_layout.py` SHALL usar unidades canônicas (`MHz`, `MB`, `°C`, `KB/s`), somar `vram_use + vram_shared` onde a VRAM é agregada, usar conversões lineares nos `label` e manter os PNGs de prévia dentro de cada layout.

#### Scenario: Geração de preview dos layouts padrão com telemetria canônica
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/default_240x320/layout.yml` e `layouts/default_320x240/layout.yml` com telemetria padrão em `MHz`, `MB`, `°C` e `KB/s`
- **THEN** os rótulos exibem os valores convertidos conforme a unidade impressa no layout (`GHz` ou `MHz`, `GB`, `MB/s`), cada bloco CPU/GPU do layout `240x320` utiliza um único widget `chart_multi` com 4 séries e os gráficos refletem corretamente suas faixas configuradas

#### Scenario: Geração de preview do layout vertical com bloco de rede
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/default_240x320/layout.yml` com telemetria canônica incluindo `net_down: 5120` e `net_up: 1024`
- **THEN** o layout vertical renderiza os blocos `CPU`, `GPU`, `FPS` (`72 px`) e `NET` (`58 px`) sem sobreposição entre seções, exibindo `net_chart` com `auto_scale: true` e legendas alinhadas em `"5.0 MB/s"` e `"1.0 MB/s"`

#### Scenario: Preservação da VRAM agregada nos layouts existentes
- **WHEN** `layouts/default_240x320/layout.yml`, `layouts/default_320x240/layout.yml` e `layouts/grid_320x240/layout.yml` exibem VRAM total e recebem `vram_use: 4096` e `vram_shared: 1024`
- **THEN** seus rótulos e gráficos de VRAM avaliam `vram_use + vram_shared` (convertido com `/ 1024` quando exibido em `GB`), exibindo `"5.0"` GB enquanto cada pasta de layout possui suas prévias PNG atualizadas

### Requirement: Fallback seguro de fonte padrão e ordem de liberação de recursos
O firmware SHALL liberar os objetos LVGL da tela ativa antes de desalocar buffers de fontes dinâmicas e ícones durante troca de layout ou retorno à splash, e SHALL utilizar uma fonte embutida válida como fallback caso um layout não carregue fontes dinâmicas.

#### Scenario: Layout sem fontes dinâmicas carregadas
- **WHEN** um `layout_config` é processado sem seção `fonts` ou sem nenhuma fonte dinâmica válida
- **THEN** os widgets `label` recebem a fonte padrão embutida válida do firmware em vez de ponteiro nulo

#### Scenario: Substituição de layout em execução
- **WHEN** um novo `layout_config` chega enquanto outro layout já está renderizado na tela
- **THEN** o firmware limpa os objetos LVGL da tela ativa antes de liberar os descritores de fontes e ícones antigos para evitar ponteiros pendentes e reduzir fragmentação de heap

### Requirement: Layout grid_320x240 em grade 2x2
O repositório SHALL disponibilizar o layout autocontido `layouts/grid_320x240/layout.yml` (com suas fontes em `layouts/grid_320x240/fonts/`) organizado em grade `2x2` para tela `320x240`, exibindo gráficos de `CPU` (`chart_multi`), `GPU` (`chart_multi`), `FPS` (`chart`) e `NET` (`chart`) com legendas abaixo de cada gráfico — incluindo duas linhas explícitas para Download e Upload no bloco `NET` — sem alterar `default_320x240` nem `default_240x320`.

#### Scenario: Carregamento e prévia visual de grid_320x240
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/grid_320x240/layout.yml` com telemetria canônica (`MHz`, `MB`, `°C`, `KB/s`) e `SerialDevice.get_layout_payload()` gera o frame de configuração
- **THEN** os 4 quadrantes (`CPU`, `GPU`, `FPS` e `NET`) são renderizados sem sobreposição entre gráficos ou rótulos, com as conversões lineares aplicadas na exibição (`GHz`, `GB`, `MB/s`), duas linhas no bloco `NET` e payload compatível com o limite de `49152` bytes do firmware

### Requirement: Layout grid_6_320x240 em grade 2x3
O repositório SHALL disponibilizar o layout autocontido `layouts/grid_6_320x240/layout.yml` (com suas fontes em `layouts/grid_6_320x240/fonts/` e previews PNG na mesma pasta) em grade `2 x 3` para `320x240`, exibindo `CPU` e `GPU` com `chart_multi`, `RAM GB`, `VRAM GB`, `NET Mbps` e `FPS` com `chart` em eixo compartilhado, convertendo `net_down` e `net_up` (`KB/s`) para `Mbps` fixo na exibição (`* 0.008192`).

#### Scenario: Carregamento e prévia visual de grid_6_320x240
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/grid_6_320x240/layout.yml` com telemetria canônica (`ram_use`, `ram_swap`, `vram_use`, `vram_shared`, `cpu_*`, `gpu_*`, `net_*`, `fps_out*`) e `SerialDevice.get_layout_payload()` gera o payload
- **THEN** os 6 blocos (`CPU`, `RAM GB`, `NET Mbps`, `GPU`, `VRAM GB`, `FPS`) são exibidos em duas colunas alinhadas com títulos acima de gráficos uniformes (`40 px`) sem sobreposição e legendas `Now`/`Swp`, `Now`/`Shr`, `Dn`/`Up` (em `Mbps`, ex.: `41.9 Dn` e `8.4 Up`) e `Now`/`Min`, gerando previews dentro de `layouts/grid_6_320x240/` com frame serializado dentro de `49152` bytes, mantendo os layouts anteriores inalterados em `MB/s`
