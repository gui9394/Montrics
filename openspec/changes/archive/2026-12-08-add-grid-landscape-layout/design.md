# Design

## Context

Com `chart`, `chart_multi`, expressões lineares no campo `value` e o provedor de rede (`net_down`, `net_up` em `KB/s`) já suportados pelo daemon e pelo firmware ESP32, criar um layout horizontal dedicado em `layouts/grid_320x240/` permite aproveitar os `320 px` de largura da tela em grade `2x2` sem sobrecarregar `layouts/default_240x320/` nem substituir `layouts/default_320x240/`.

## Goals / Non-Goals

**Goals:**
- Disponibilizar pasta autocontida `layouts/grid_320x240/` (`layout.yml` + `fonts/roboto_bold.ttf` + `fonts/roboto_medium.ttf`) compatível com o pipeline do daemon e com o limite de `49152` bytes de `layout_config`.
- Distribuir `CPU`, `GPU`, `FPS` e `NET` em 4 cards uniformes de `144 x 106 px` com bom respiro horizontal (`16 px`) e vertical, cada qual com gráfico largo em cima (`144 x 64 px`), título no topo esquerdo e legendas abaixo em colunas alinhadas (`dot_*` à frente -> valor `#FFFFFF` alinhado à direita com folga para `>= 10.0` GB, `>= 100` FPS e `>= 100.0` MB/s -> unidade `#B0BEC5` alinhada à esquerda), com `1` casa decimal em GHz.
- Exibir Download (`net_down`, `#ED1C24`) e Upload (`net_up`, `#FFFFFF`) em 2 linhas dedicadas no card `NET`.

**Non-Goals:**
- Modificar `service/`, `firmware/`, `layouts/default_240x320/` ou `layouts/default_320x240/`.

## Decisions

### 1. Geometria exata da grade `2x2` (`320 x 240 px`)
- **Margens e espaçamentos:** `8 px` externos nas 4 bordas, **`16 px`** de calha horizontal central e **`12 px`** de calha vertical entre os blocos:
  - Coluna esquerda: `x = 8..151` (`w = 144`); Coluna direita: `x = 168..311` (`w = 144`).
  - Linha superior (`CPU` e `GPU`): `y = 8..113` (`h = 106`).
  - Linha inferior (`FPS` e `NET`): `y = 126..231` (`h = 106`).
- **Estrutura interna de cada card (`144 x 106 px`):**
  - **Gráfico:** `w = 144`, `h = 64` (`top = card_y`, `bottom = card_y + 63`), com rótulo de título (`CPU`, `GPU`, `FPS`, `NET`) sobreposto no **topo esquerdo** sobre tarja `#000000`.
  - **Área de legendas abaixo do gráfico (`card_y + 69 .. card_y + 105`):**
    - Em `CPU`, `GPU` e `FPS`: grade `2 x 2` em duas sub-colunas com `dot_*` (`6x6 px`) alinhadas à esquerda de cada sub-coluna (`x = 8` / `86` nos cards à esquerda e `x = 168` / `246` nos cards à direita), valor em `#FFFFFF` alinhado pela direita com faixa reservada fixa (`28 px` na sub-coluna A para `>= 10.0` GB e `>= 100` FPS; `24 px` na sub-coluna B para `100 %` e `>= 100` FPS) e unidade em `#B0BEC5` alinhada à esquerda `3 px` após o valor (`x = 49` / `123` e `x = 209` / `283`), mantendo `cpu_clock`/`gpu_clock` em `"%.1f"` GHz com fontes `roboto_bold_14` + `roboto_medium_12`.
    - Em `NET`: 2 linhas empilhadas ocupando a largura do card (`144 px`), mantendo as bolinhas (`dot_net_down` em `#ED1C24` e `dot_net_up` em `#FFFFFF`) em `x = 168` alinhadas com a sub-coluna A da `GPU`, valor em `#FFFFFF` alinhado à direita com `36 px` reservados para valores `>= 100.0` MB/s (`x: -106`) e rótulo `"MB/s Down"` / `"MB/s Up"` em `#B0BEC5` alinhado em `x = 217`.

### 2. Fontes locais e orçamento do payload serial
- **Escolha:** Copiar `roboto_bold.ttf` e `roboto_medium.ttf` para `layouts/grid_320x240/fonts/` e usar `charset: "numeric"` nas fontes numéricas de valores (`roboto_bold_14`) e `charset: "ascii"` ou `"default"` apenas para títulos/unidades (`roboto_bold_16`, `roboto_medium_12`), mantendo o frame MessagePack bem abaixo de `49152` bytes e reduzindo uso de RAM LVGL/heap no ESP32.
- **Verificação:** Validar tamanho real do frame gerado por `SerialDevice.get_layout_payload()` e renderização pixel-perfect via `scripts/preview_layout.py` (incluindo estado com e sem `fg_active`).

### 3. Escalas e paleta de cores consistentes
- `cpu_chart` (`chart_multi`): `cpu_temp` (`#969797`, `0..100`), `cpu_clock` (`#FF4D4D`, `0..6000`), `ram_use` (`#FFFFFF`, `auto_scale: true, y_min: 0`), `cpu_use` (`#ED1C24`, `0..100`).
- `gpu_chart` (`chart_multi`): `gpu_temp` (`#969797`, `0..100`), `gpu_clock` (`#FF4D4D`, `0..3000`), `vram_use` (`#FFFFFF`, `auto_scale: true, y_min: 0`), `gpu_use` (`#ED1C24`, `0..100`).
- `fps_chart` (`chart`, `auto_scale: true, y_min: 0`): `fps_out` (`#ED1C24`), `fps_out_min` (`#FF4D4D`), `fps_app` (`#FFFFFF`, `condition: "fg_active"`), `fps_app_min` (`#969797`, `condition: "fg_active"`).
- `net_chart` (`chart`, `auto_scale: true, y_min: 0`): `net_up` (`#FFFFFF`), `net_down` (`#ED1C24`).

## Risks / Trade-offs

- **Colisão horizontal em sub-colunas de `72 px` quando o valor possui 4–5 dígitos (ex.: `4.20 GHz`, `100 %`)** → **Mitigation:** Uso de `roboto_bold_14` para valores + ajuste fino de coordenadas `x` e inspeção visual obrigatória do PNG gerado via `scripts/preview_layout.py`.
- **Exceder limite de `49152` bytes com 3 definições de fontes** → **Mitigation:** Usar `charset: "numeric"` em `roboto_bold_14` e validar explicitamente `len(encode_frame(payload)) <= 49152` nas tarefas.
