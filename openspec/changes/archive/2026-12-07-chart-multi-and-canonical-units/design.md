# Design

## Context

Atualmente (`proposal.md`), a renderização de gráficos e formatação de telemetria sofre de três acoplamentos:
1. `SerialDevice` (`service/device/serial_device.py`) converte `cpu_clock`, `gpu_clock`, `ram_use`, `vram_use`, `cpu_temp` e `gpu_temp` segundo `DaemonConfig`, gerando incompatibilidade entre o `config.toml` do usuário e as unidades estáticas escritas nos `layout.yml`.
2. `ui_widget_factory.cpp` inicializa todo `chart` com `y_max` padrão `144`, `ui_binding_manager.cpp` trunca o valor de entrada para `int` (`val.as<int>()`) e força piso de `60` quando `ct.y_max >= 60`, impedindo o `auto_scale` de descer para métricas de faixa baixa ou fracionária.
3. No LVGL 8.4 (`lv_chart`), um widget só expõe dois eixos Y inteiros (`LV_CHART_AXIS_PRIMARY_Y` e `LV_CHART_AXIS_SECONDARY_Y`), o que levou `layouts/default_240x320/layout.yml` a empilhar 4 widgets `chart` separados na CPU e 4 na GPU.

Restrições críticas: ESP32-WROOM-32 sem PSRAM (`LV_MEM_SIZE = 48 KB` no LVGL) e taxa serial padrão de `460800` bps em MessagePack.

## Goals / Non-Goals

**Goals:**
- Emitir unidades canônicas inteiras (`MHz`, `MB` em MiB, `°C`) no pacote `data` do daemon e remover `freq_unit`, `mem_unit`, `temp_unit` da configuração/serialização mantendo retrocompatibilidade ao carregar `config.toml` legado.
- Avaliar expressões lineares simples em `value` (`chave [*|/ fator] [+|- offset]`) compiladas na carga do layout no firmware e em `scripts/preview_layout.py`.
- Suportar `type: chart` (escala compartilhada no widget) e `type: chart_multi` (escala por série) com normalização interna `[0..1000]` no LVGL 8.4 e autoescala real em `float` sem piso travado em `144`/`60`.
- Consolidar os gráficos empilhados de CPU e GPU em `layouts/default_240x320/layout.yml` para `chart_multi` (economizando 6 widgets `lv_chart` em RAM LVGL) e explicitar escalas e conversões nos layouts padrão e em `docs/layout.md`.

**Non-Goals:**
- Parser completo de expressões matemáticas arbitrárias (parênteses, múltiplas chaves por widget, funções trigonométricas).
- Desenho de eixos, ticks ou rótulos numéricos dentro da área do `lv_chart`.
- Alteração nos provedores de coleta (`HardwareMonitor`) ou no protocolo UDP da camada Vulkan.

## Decisions

### 1. Normalização interna para `[0 .. 1000]` no `lv_chart`
- **Escolha:** Todo widget `chart` e `chart_multi` configura a faixa do eixo primário do LVGL uma única vez como `lv_chart_set_range(chart, LV_CHART_AXIS_PRIMARY_Y, 0, 1000)` e mapeia valores em `float` via `clamp((v - y_min) / (y_max - y_min), 0.0f, 1.0f) * 1000.0f`.
- **Motivação:** Permite quantas escalas independentes forem necessárias no mesmo widget `lv_chart` (superando o limite de 2 eixos do LVGL 8.4) e dá resolução de 0,1% da altura mesmo para métricas decimais (`ft_out`, `GHz` customizado) sem depender de `lv_coord_t` diretamente na grandeza física.
- **Alternativas consideradas:**
  - *Usar `PRIMARY_Y` e `SECONDARY_Y` do LVGL:* suporta no máximo 2 séries com escalas diferentes e ainda truncaria `float` para inteiro em faixas pequenas (`0..3`). Descartada.
  - *Manter múltiplos `lv_chart` sobrepostos:* consome ~4x mais objetos LVGL no pool de 48 KB e impede `chart_multi`. Descartada.

### 2. Re-normalização do histórico quando `auto_scale` ajusta os limites
- **Escolha:** Manter buffer circular de `float` com os últimos `points` valores brutos por escopo de escala (`chart` no tipo `chart`; cada série `auto_scale: true` no tipo `chart_multi`). Sempre que `eff_min` ou `eff_max` mudar (incluindo decaimento natural quando picos antigos saem da janela ou expansão com novos valores), recalcular os `points` pontos visíveis da(s) série(s) vinculada(s) via `lv_chart_get_y_array()` respeitando o anel de escrita (`lv_chart_get_x_start_point()` / pontos `LV_CHART_POINT_NONE`) e chamar `lv_chart_refresh()`.
- **Uso de RAM:** 30 pontos × 4 bytes (`float`) = `120` bytes por histórico dinâmico. Ao consolidar 6 `lv_chart` em `default_240x320`, a economia líquida no heap/LVGL supera amplamente esses buffers.
- **Cálculo da faixa dinâmica (sem piso em `144`/`60`):**
  - Se `y_min` for definido no YAML, usa-o como piso fixo (típico: `0`); se omitido, acompanha o mínimo observado na janela.
  - O teto parte do máximo observado na janela (respeitando eventual `y_max` inicial caso informado junto de `auto_scale: true`), adiciona pequena folga/arredondamento proporcional à ordem de grandeza (ex.: passo adaptativo baseado em `span` em potência de 10, evitando divisão por zero com `span mínimo > 0`) — funcionando igualmente para `span = 2.5` (`ft_out`), `span = 45` (`fps`) ou `span = 12000` (`ram_use` em MB).

### 3. Dois tipos separados: `chart` vs `chart_multi`
- **Escolha:** `type: chart` mantém escala única no widget (com `auto_scale`, `y_min`, `y_max` no nível do gráfico); `type: chart_multi` lê `auto_scale`, `y_min`, `y_max` exclusivamente de cada entrada em `series` (`ChartSeriesScale`).
- **Motivação:** Evita ambiguidade de precedência ou atributos de `scale_group`: gráficos de séries comparáveis (`fps_chart`) usam `chart`, enquanto gráficos de grandezas distintas (`cpu_chart`, `gpu_chart`) usam `chart_multi`.
- **Fallback defensivo mínimo no parser:** Caso um layout de usuário omita `auto_scale` em `chart` ou numa série de `chart_multi`, se `y_max` foi especificado assume `auto_scale = false`; se `y_max` foi omitido assume `auto_scale = true` e `y_min = 0` (com `y_max` inicial dinâmico calculado na chegada dos dados). Nos layouts padrão, todas as séries e charts declaram os parâmetros explicitamente.

### 4. Expressão linear compilada em `DynamicExpr` (`value`)
- **Escolha:** Estender `DynamicExpr` em `ui_expression.h`/`.cpp` com `float scale = 1.0f`, `float offset = 0.0f` e `bool has_math = false`. Em `UI_ParseExpression(expr, false)` (apenas quando não é expressão booleana `!`, `>`, `<`, `>=`, `<=`), interpretar sufixos opcionais na forma `key [(*|/) factor] [(+|-) offset]` (ex.: `"cpu_clock / 1000"`, `"ram_use / 1024"`, `"cpu_temp * 1.8 + 32"`).
- **Avaliação em `label`:** Quando `bind.expr.has_math` é verdadeiro, calcular `float res = val.as<float>() * scale + offset` e formatar respeitando `bind.format` (`"%.2f"`, `"%.1f"`, `"{val}"`, etc.) em `UI_FormatLabelFloat` / `UI_FormatLabelValue`, sem alterar o valor no `JsonDocument`.
- **Preview Python:** Implementar a mesma função de avaliação linear (`evaluate_value_expr`) em `scripts/preview_layout.py` e remover o hack `is_ghz` de `_build_default_telemetry()`, gerando telemetria padrão em `MHz`, `MB` e `°C`.

### 5. Unidades canônicas no daemon e limpeza de `DaemonConfig`
- **Escolha:** Em `service/device/serial_device.py`:
  - Remover `_convert_temp`, `_convert_freq`, `_convert_mem`.
  - `_format_telemetry_payload` envia `cpu_clock = int(cpu.cpu_clock)`, `gpu_clock = int(gpu.gpu_clock)`, `ram_use = round(cpu.ram_bytes / (1024**2))`, `vram_use = round(gpu.vram_bytes / (1024**2))`, `cpu_temp = int(cpu.cpu_temp)`, `gpu_temp = int(gpu.gpu_temp)`.
- Em `service/config/models.py` e `manager.py`: remover `temp_unit`, `mem_unit`, `freq_unit` de `DaemonConfig` e do log de startup; `DaemonConfig.from_dict()` já filtra por `cls.__dataclass_fields__`, garantindo tolerância automática a `config.toml` antigos.

### 6. Configuração dos layouts padrão
- **`layouts/default_240x320/layout.yml`:**
  - Bloco CPU: 1 `chart_multi` (`cpu_chart`) com séries declaradas na ordem de sobreposição `cpu_temp` (`#969797`, `0..100`), `cpu_clock` (`#FF4D4D`, `0..6000`), `ram_use` (`#FFFFFF`, `auto_scale: true, y_min: 0`) e `cpu_use` (`#ED1C24`, `0..100`, desenhada por cima). Legenda listada verticalmente na ordem `mem -> use -> clock -> temp`, com passo uniforme (`26px`) alinhando o topo da primeira linha ao topo do gráfico e a base da última linha à base do gráfico (`val y = 7, 33, 59, 85`). Labels: `cpu_clock / 1000` (`%.2f`), `ram_use / 1024` (`%.1f`).
  - Bloco GPU: 1 `chart_multi` (`gpu_chart`) com séries na mesma ordem e paleta `gpu_temp` (`#969797`, `0..100`), `gpu_clock` (`#FF4D4D`, `0..3000`), `vram_use` (`#FFFFFF`, `auto_scale: true, y_min: 0`) e `gpu_use` (`#ED1C24`, `0..100`), e legenda na ordem `mem -> use -> clock -> temp` alinhada às bordas do gráfico (`val y = 112, 138, 164, 190`). Labels: `gpu_clock / 1000` (`%.2f`), `vram_use / 1024` (`%.1f`).
  - Bloco FPS: `fps_chart` como `type: chart` com `auto_scale: true, y_min: 0`, com legenda distribuída entre topo e base do gráfico (`val y = 217, 243, 269, 295`).
- **`layouts/default_320x240/layout.yml`:**
  - Labels de `cpu_clock` e `gpu_clock` mantêm valor direto em `MHz`; labels `ram_use` e `vram_use` passam a `"ram_use / 1024"` e `"vram_use / 1024"` com `format: "%.1f"`; `fps_chart` usa `type: chart` com `auto_scale: true, y_min: 0`, com legenda distribuída do topo à base do gráfico (`val y = 131, 158, 186, 213`).

## Risks / Trade-offs

- **Usuários com `layout.yml` customizado existente esperando `cpu_clock` em GHz ou `cpu_temp` em °F do daemon** → **Mitigation:** Documentar claramente no changelog/PR e em `docs/layout.md` a migração para `value: "cpu_clock / 1000"` / `value: "ram_use / 1024"` / `value: "cpu_temp * 1.8 + 32"`.
- **Índice circular do array interno do LVGL ao re-normalizar pontos históricos no ESP32** → **Mitigation:** Ler o índice inicial real do anel via API do LVGL (`lv_chart_get_x_start_point` / `LV_CHART_UPDATE_MODE_SHIFT` — onde `ser->y_points[0..cnt-1]` no modo padrão `SHIFT` do LVGL 8.4 desloca para o fim, ou mapear usando `x_start_point` se aplicável) e validar visualmente + em teste/compilação PlatformIO.
- **Saturação de curvas quando picos superam `y_max` fixo (ex.: CPU > 6000 MHz ou Temp > 100 °C)** → **Mitigation:** O `clamp` para `[0..1000]` garante que o ponto encoste na borda superior sem overflow de coordenada nem corrupção visual no `lv_chart`.
