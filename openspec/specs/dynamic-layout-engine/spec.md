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
O firmware SHALL construir widgets `label`, `image`, `chart`, `chart_multi`, `box`/`dot`/`rect` e `bar` a partir do payload `layout_config`, atualizar visibilidade (`condition`) por expressões lógicas (`!`, `>`, `<`, `>=`, `<=`, truthy) e avaliar o campo `value` suportando tanto chaves diretas/expressões lógicas quanto expressões aritméticas lineares simples (`chave [*|/ fator] [+|- offset]`) para conversão na exibição.

#### Scenario: Ocultação condicional de série de gráfico e widget
- **WHEN** um widget ou série de `chart`/`chart_multi` define `condition: "fg_active"` e o pacote `data` traz `fg_active: false`
- **THEN** o firmware oculta o widget ou a série correspondente no gráfico LVGL sem apagar o histórico das demais séries

#### Scenario: Conversão aritmética linear apenas na exibição de labels
- **WHEN** um widget `label` define `value: "cpu_clock / 1000"` com `format: "%.2f"` e outro define `value: "cpu_temp * 1.8 + 32"` com `format: "%.0f"`, e o pacote `data` traz `cpu_clock: 4250` e `cpu_temp: 60`
- **THEN** o motor de UI exibe `"4.25"` e `"140"`, respectivamente, mantendo os valores brutos do protocolo intactos para os demais widgets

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
Os layouts padrão (`layouts/default_240x320/layout.yml` e `layouts/default_320x240/layout.yml`) e o simulador `scripts/preview_layout.py` SHALL utilizar unidades canônicas no protocolo (`MHz`, `MB`, `°C`), expressões lineares nos `label` onde a exibição requer outra unidade (`GHz`, `GB`) e especificação explícita de escala em cada `chart` e cada série de `chart_multi`, consolidando os blocos de CPU e GPU de `layouts/default_240x320/layout.yml` em um único `chart_multi` por bloco.

#### Scenario: Geração de preview dos layouts padrão com telemetria canônica
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/default_240x320/layout.yml` e `layouts/default_320x240/layout.yml` com telemetria padrão em `MHz`, `MB` e `°C`
- **THEN** os rótulos exibem os valores convertidos conforme a unidade impressa no layout (`GHz` ou `MHz`, `GB`), cada bloco CPU/GPU do layout `240x320` utiliza um único widget `chart_multi` com 4 séries e os gráficos refletem corretamente suas faixas configuradas

### Requirement: Fallback seguro de fonte padrão e ordem de liberação de recursos
O firmware SHALL liberar os objetos LVGL da tela ativa antes de desalocar buffers de fontes dinâmicas e ícones durante troca de layout ou retorno à splash, e SHALL utilizar uma fonte embutida válida como fallback caso um layout não carregue fontes dinâmicas.

#### Scenario: Layout sem fontes dinâmicas carregadas
- **WHEN** um `layout_config` é processado sem seção `fonts` ou sem nenhuma fonte dinâmica válida
- **THEN** os widgets `label` recebem a fonte padrão embutida válida do firmware em vez de ponteiro nulo

#### Scenario: Substituição de layout em execução
- **WHEN** um novo `layout_config` chega enquanto outro layout já está renderizado na tela
- **THEN** o firmware limpa os objetos LVGL da tela ativa antes de liberar os descritores de fontes e ícones antigos para evitar ponteiros pendentes e reduzir fragmentação de heap
