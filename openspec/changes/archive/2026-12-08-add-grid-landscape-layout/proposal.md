# Proposal

## Why

O layout vertical `240x320` com quatro blocos empilhados (`CPU`, `GPU`, `FPS` e `NET`) fica denso verticalmente e com pouco espaço para legendas amplas, enquanto `layouts/default_320x240/layout.yml` exibe apenas o gráfico de FPS. Em orientação horizontal (`320x240`), uma grade `2x2` de cards oferece largura e respiro visual muito maiores para exibir os 4 gráficos simultaneamente com legendas legíveis e sem sobreposição.

## What Changes

- **Novo layout horizontal em pasta dedicada (`layouts/grid_320x240/`):** Criação de `layouts/grid_320x240/layout.yml` e suas fontes Roboto locais (`roboto_bold.ttf` e `roboto_medium.ttf`), mantendo `layouts/default_320x240/layout.yml` e `layouts/default_240x320/layout.yml` inalterados.
- **Grade `2x2` de cards em `320x240 px`:** Quatro quadrantes (`CPU` no topo esquerdo, `GPU` no topo direito, `FPS` na base esquerda e `NET` na base direita), cada um composto por gráfico largo (`148 x 66 px`) com título no canto inferior esquerdo e legendas abaixo (`2x2` em `CPU`, `GPU` e `FPS`; `2` linhas explícitas para Download e Upload em `NET`).
- **Uso completo de `chart_multi`, `chart` e unidades canônicas:** `cpu_chart` e `gpu_chart` em `type: chart_multi` (ordem `temp -> clock -> mem -> use`, `mem` `#FFFFFF` / `temp` `#969797`), `fps_chart` e `net_chart` em `type: chart` (`auto_scale: true, y_min: 0`), com conversões lineares nos rótulos (`"/ 1000"` para `GHz`, `"/ 1024"` para `GB` e `MB/s`).

### Out of Scope

- Alterações no daemon Python (`service/`), no firmware ESP32-2432S028 (`firmware/`) ou na camada Vulkan (`vulkan_layer/`).
- Modificação de `layouts/default_240x320/layout.yml` ou `layouts/default_320x240/layout.yml`.
- Troca automática de `layout_file` ou `screen_rotation` em `~/.config/Montrics/config.toml` do usuário.

## Capabilities

### New Capabilities
- Nenhuma (adiciona um novo layout oficial consumindo os recursos já especificados de `dynamic-layout-engine`).

### Modified Capabilities
- `dynamic-layout-engine`: Adição do layout `layouts/grid_320x240/layout.yml` em grade `2x2` (`320x240 px`) com gráficos para CPU, GPU, FPS e NET (2 linhas).

## Impact

- Novos arquivos: `layouts/grid_320x240/layout.yml` e `layouts/grid_320x240/fonts/{roboto_bold.ttf, roboto_medium.ttf}`.
- Documentação: menção opcional/exemplo de uso em `docs/layout.md` ou validação visual em `scripts/preview_layout.py` (sem alterar código de produção).
