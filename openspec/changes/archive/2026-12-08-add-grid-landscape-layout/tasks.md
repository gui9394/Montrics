# Tasks

## 1. Estrutura e criação do layout `layouts/grid_320x240`

- [x] 1.1 Criar `layouts/grid_320x240/fonts/` copiando `roboto_bold.ttf` e `roboto_medium.ttf` de `layouts/default_240x320/fonts/` e verificar a presença dos arquivos de fonte no diretório.
- [x] 1.2 Criar `layouts/grid_320x240/layout.yml` em grade `2x2` (`320x240`, 4 quadrantes de `148x108 px`) com `cpu_chart` (`chart_multi`), `gpu_chart` (`chart_multi`), `fps_chart` (`chart`) e `net_chart` (`chart`), títulos no canto inferior esquerdo, legendas `2x2` em CPU/GPU/FPS e `2` linhas explícitas para Download/Upload em NET, verificando o carregamento e tamanho do payload serial (`<= 49152` bytes) via `SerialDevice.get_layout_payload()` em teste unitário ou de validação em `service/tests/test_serial_device.py`.

## 2. Validação visual e documentação

- [x] 2.1 Renderizar previews PNG de `layouts/grid_320x240/layout.yml` (com `--fg` e `--no-fg`) via `scripts/preview_layout.py` e inspecionar visualmente confirmando ausência de colisões horizontais/verticais, alinhamento das legendas e clareza dos gráficos.
- [x] 2.2 Documentar `layouts/grid_320x240/layout.yml` na seção de exemplos/uso de `docs/layout.md` e validar a suíte `pytest` + `openspec validate add-grid-landscape-layout --strict`.
