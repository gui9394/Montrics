# Tasks

## 1. Protocolo canônico e limpeza de DaemonConfig (`service/`)

- [x] 1.1 Remover `temp_unit`, `mem_unit` e `freq_unit` de `service/config/models.py` e ajustar o log de carga em `service/config/manager.py`, verificando que `DaemonConfig.from_dict` ignora essas chaves quando presentes em `config.toml` legado.
- [x] 1.2 Remover `_convert_temp`, `_convert_freq` e `_convert_mem` de `service/device/serial_device.py` e atualizar `_format_telemetry_payload` para emitir sempre inteiros canônicos (`cpu_clock`/`gpu_clock` em `MHz`, `ram_use`/`vram_use` em `MB` via `round(bytes / 1024**2)` e `cpu_temp`/`gpu_temp` em `°C`).
- [x] 1.3 Atualizar `service/tests/test_serial_device.py`, `service/tests/test_vulkan_layer.py` e `scripts/test_sender.py` para unidades canônicas inteiras e tolerância a `config.toml` legado, verificando aprovação completa da suíte com `poetry -C service run pytest tests`.

## 2. Expressões lineares e gráficos `chart` / `chart_multi` no firmware ESP32

- [x] 2.1 Estender `DynamicExpr` em `firmware/ESP32-2432S028/src/ui/ui_expression.h` e `ui_expression.cpp` para compilar expressões lineares simples `chave [*|/ fator] [+|- offset]` (além de expressões lógicas e chaves diretas) e atualizar `firmware/ESP32-2432S028/src/ui/ui_format.{h,cpp}` para formatar o resultado numérico avaliado respeitando `format`.
- [x] 2.2 Refatorar `firmware/ESP32-2432S028/src/ui/ui_binding_manager.{h,cpp}` e `ui_widget_factory.cpp` para suportar `chart` (escala compartilhada no widget) e `chart_multi` (escala independente por série em `series`), normalizando valores em `float` para `[0..1000]` no `lv_chart`, removendo o piso fixo de `144`/`60` no `auto_scale` e re-normalizando os pontos históricos via `lv_chart_get_y_array` + `lv_chart_refresh` quando a faixa dinâmica muda.
- [x] 2.3 Compilar o firmware no DevContainer (`pio run` em `firmware/ESP32-2432S028`) e verificar build sem erros de compilação ou linkagem.

## 3. Simulador visual, layouts padrão e documentação

- [x] 3.1 Atualizar `scripts/preview_layout.py` para avaliar expressões lineares em `value`, remover o fallback `is_ghz` de `_build_default_telemetry()` (usando inteiros canônicos `MHz`, `MB`, `°C`), corrigir `chart` e adicionar suporte completo a `chart_multi` normalizando por `[0..1000]` sem piso artificial em `144`/`60`.
- [x] 3.2 Atualizar `layouts/default_240x320/layout.yml` (consolidando CPU e GPU em widgets `chart_multi` com escalas explícitas por série, `fps_chart` em `type: chart` com `auto_scale: true, y_min: 0` e conversões `"cpu_clock / 1000"`, `"gpu_clock / 1000"`, `"ram_use / 1024"`, `"vram_use / 1024"` nos rótulos) e `layouts/default_320x240/layout.yml` (rótulos `GB` via `"/ 1024"` e `fps_chart` explícito), renderizando previews PNG de ambos via `scripts/preview_layout.py` para conferência visual.
- [x] 3.3 Atualizar `docs/layout.md` documentando as expressões aritméticas em `value` para conversão apenas na exibição, os widgets `chart` e `chart_multi` e os exemplos completos atualizados, validando a especificação completa do change com `openspec validate chart-multi-and-canonical-units --strict`.
- [x] 3.4 Em `layouts/default_240x320/layout.yml`, reordenar `series` de `cpu_chart` e `gpu_chart` para `temp, clock, mem, use`, reordenar as legendas para `mem, use, clock, temp`, trocar as cores entre `mem` (`#FFFFFF`) e `temp` (`#969797`), e distribuir verticalmente todas as legendas de `layouts/default_240x320/layout.yml` (CPU, GPU e FPS) e `layouts/default_320x240/layout.yml` (FPS) alinhando o topo da primeira linha ao topo do gráfico e a base da última à base do gráfico, gerando e inspecionando os novos PNGs via `scripts/preview_layout.py`.
