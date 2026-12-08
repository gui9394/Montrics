## ADDED Requirements

### Requirement: Layout grid_320x240 em grade 2x2
O repositório SHALL disponibilizar o layout autocontido `layouts/grid_320x240/layout.yml` (com suas fontes em `layouts/grid_320x240/fonts/`) organizado em grade `2x2` para tela `320x240`, exibindo gráficos de `CPU` (`chart_multi`), `GPU` (`chart_multi`), `FPS` (`chart`) e `NET` (`chart`) com legendas abaixo de cada gráfico — incluindo duas linhas explícitas para Download e Upload no bloco `NET` — sem alterar `default_320x240` nem `default_240x320`.

#### Scenario: Carregamento e prévia visual de grid_320x240
- **WHEN** `scripts/preview_layout.py` renderiza `layouts/grid_320x240/layout.yml` com telemetria canônica (`MHz`, `MB`, `°C`, `KB/s`) e `SerialDevice.get_layout_payload()` gera o frame de configuração
- **THEN** os 4 quadrantes (`CPU`, `GPU`, `FPS` e `NET`) são renderizados sem sobreposição entre gráficos ou rótulos, com as conversões lineares aplicadas na exibição (`GHz`, `GB`, `MB/s`), duas linhas no bloco `NET` e payload compatível com o limite de `49152` bytes do firmware
