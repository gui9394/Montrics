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
O firmware SHALL construir widgets `label`, `image`, `chart`, `box`/`dot`/`rect` e `bar` a partir do payload `layout_config` e atualizar valores e visibilidade (`condition`) usando expressões lógicas (`!`, `>`, `<`, `>=`, `<=`, truthy).

#### Scenario: Ocultação condicional de série de gráfico e widget
- **WHEN** um widget ou série de `chart` define `condition: "fg_active"` e o pacote `data` traz `fg_active: false`
- **THEN** o firmware oculta o widget ou a série correspondente no gráfico LVGL sem apagar o histórico das demais séries

### Requirement: Fallback seguro de fonte padrão e ordem de liberação de recursos
O firmware SHALL liberar os objetos LVGL da tela ativa antes de desalocar buffers de fontes dinâmicas e ícones durante troca de layout ou retorno à splash, e SHALL utilizar uma fonte embutida válida como fallback caso um layout não carregue fontes dinâmicas.

#### Scenario: Layout sem fontes dinâmicas carregadas
- **WHEN** um `layout_config` é processado sem seção `fonts` ou sem nenhuma fonte dinâmica válida
- **THEN** os widgets `label` recebem a fonte padrão embutida válida do firmware em vez de ponteiro nulo

#### Scenario: Substituição de layout em execução
- **WHEN** um novo `layout_config` chega enquanto outro layout já está renderizado na tela
- **THEN** o firmware limpa os objetos LVGL da tela ativa antes de liberar os descritores de fontes e ícones antigos para evitar ponteiros pendentes e reduzir fragmentação de heap
