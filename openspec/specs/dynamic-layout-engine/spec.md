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
O firmware SHALL construir widgets e atualizar `condition` e `value` suportando chaves diretas e caminhos aninhados com notação de ponto (`<id>.<prop>`), expressões lógicas, conversões lineares e soma/subtração entre dois caminhos (`(a.x + a.y) [*|/ fator] [+|- offset]` ou `a.x + a.y`) sem alocar strings temporárias no loop de atualização.

#### Scenario: Ocultação condicional de série de gráfico e widget
- **WHEN** um widget ou série de `chart`/`chart_multi` define `condition: "frame.fg_active"` e o pacote `data` traz `{"type": "data", "frame": {"fg_active": false}}`
- **THEN** o firmware oculta o widget ou a série correspondente no gráfico LVGL sem apagar o histórico das demais séries

#### Scenario: Conversão aritmética linear apenas na exibição de labels
- **WHEN** um widget `label` define `value: "cpu.clock / 1000"` com `format: "%.2f"` e outro define `value: "cpu.temp * 1.8 + 32"` com `format: "%.0f"`, e o pacote `data` traz `cpu.clock = 4250` e `cpu.temp = 60`
- **THEN** o motor de UI exibe `"4.25"` e `"140"`, respectivamente, mantendo os valores brutos do protocolo intactos para os demais widgets

#### Scenario: Soma de duas chaves e conversão linear na exibição e em gráficos
- **WHEN** um `label` define `value: "(gpu.vram_use + gpu.vram_shared) / 1024"` com `format: "%.1f"` e uma série de gráfico define `value: "gpu.vram_use + gpu.vram_shared"`, e o pacote `data` traz `gpu.vram_use = 4096` e `gpu.vram_shared = 1024`
- **THEN** o firmware e `scripts/preview_layout.py` exibem `"5.0"` no rótulo e plotam `5120` na série correspondente

### Requirement: Escala compartilhada em chart e escala independente por série em chart_multi
O motor de renderização SHALL aplicar `auto_scale`, `y_min` e `y_max` de forma compartilhada em `type: chart` e de forma independente por série em `type: chart_multi` (sem escala global no widget). Em ambos os tipos, a plotagem SHALL usar ponto flutuante normalizado para `[0..1000]`, sem piso mínimo artificial (`144`/`60`) quando `auto_scale` estiver ativo, recalculando os pontos visíveis ao mudar os limites.

#### Scenario: Gráfico chart com séries comparáveis em autoescala real
- **WHEN** um widget `type: chart` define `auto_scale: true` e `y_min: 0` (sem `y_max`) com séries `frame.fps_out` e `frame.fps_out_min` recebendo valores até `45`
- **THEN** ambas as séries compartilham o mesmo teto dinâmico ajustado aos dados observados (abaixo de `60` e `144`), mantendo proporção visual entre si sem achatamento no fundo do gráfico

#### Scenario: Gráfico chart_multi com métricas de grandezas distintas no mesmo bloco
- **WHEN** um widget `type: chart_multi` define séries `cpu.use` (`auto_scale: false`, `y_min: 0`, `y_max: 100`), `cpu.clock` (`auto_scale: false`, `y_min: 0`, `y_max: 6000`) e `ram.use` (`auto_scale: true`, `y_min: 0`)
- **THEN** cada série normaliza seu traçado no mesmo widget LVGL usando exclusivamente sua própria faixa `[y_min, y_max]` ou sua própria autoescala, sem interferir nas demais séries

#### Scenario: Série de frametime ou métrica decimal sem truncamento
- **WHEN** uma série recebe valores em ponto flutuante (ex.: `frame.ft_out` variando entre `6.8` e `16.7`) com `auto_scale: true`
- **THEN** a normalização preserva a variação fracionária na curva plotada e recalcula os pontos históricos existentes caso o intervalo dinâmico se expanda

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

### Requirement: Fallback seguro de fonte padrão e ordem de liberação de recursos
O firmware SHALL liberar os objetos LVGL da tela ativa antes de desalocar buffers de fontes dinâmicas e ícones durante troca de layout ou retorno à splash, e SHALL utilizar uma fonte embutida válida como fallback caso um layout não carregue fontes dinâmicas.

#### Scenario: Layout sem fontes dinâmicas carregadas
- **WHEN** um `layout_config` é processado sem seção `fonts` ou sem nenhuma fonte dinâmica válida
- **THEN** os widgets `label` recebem a fonte padrão embutida válida do firmware em vez de ponteiro nulo

#### Scenario: Substituição de layout em execução
- **WHEN** um novo `layout_config` chega enquanto outro layout já está renderizado na tela
- **THEN** o firmware limpa os objetos LVGL da tela ativa antes de liberar os descritores de fontes e ícones antigos para evitar ponteiros pendentes e reduzir fragmentação de heap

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

### Requirement: Gap real para série de monitor indisponível

Séries de `chart` e `chart_multi` cujo monitor esteja marcado como indisponível em `_status` SHALL receber `LV_CHART_POINT_NONE`, produzindo descontinuidade na curva, em vez de plotar zero ou congelar o eixo temporal. A autoescala SHALL ignorar pontos `NONE` e as séries de monitores disponíveis SHALL continuar plotando normalmente no mesmo pacote.

#### Scenario: GPU expira e séries viram gap

- **WHEN** `_status.gpu` é `false` e o pacote ainda traz `gpu` com valores zerados
- **THEN** as séries vinculadas a `gpu.*` recebem `LV_CHART_POINT_NONE` e as demais séries do mesmo gráfico plotam seus valores normalmente

#### Scenario: Autoescala ignora pontos de gap

- **WHEN** um gráfico com `auto_scale: true` contém pontos `NONE` no histórico
- **THEN** o cálculo de faixa considera apenas pontos efetivamente plotados, sem tratar o gap como zero

#### Scenario: Recuperação após gap

- **WHEN** `_status.gpu` volta a `true`
- **THEN** as séries de `gpu` retomam a plotagem, mantendo o trecho anterior como descontinuidade visual

#### Scenario: Zero real não é confundido com ausência

- **WHEN** `_status.gpu` é `true` e `gpu.use` vale `0`
- **THEN** a série plota `0` normalmente, sem gerar gap
