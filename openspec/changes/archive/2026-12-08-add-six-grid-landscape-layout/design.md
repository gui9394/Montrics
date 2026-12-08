# Design

## Context

Veja `proposal.md` para motivação e escopo. Hoje o protocolo emite `vram_use` somando VRAM dedicada (`mem_info_vram_used`) + compartilhada GTT (`mem_info_gtt_used`) em `AmdLinuxGpuDevice._get_vram_bytes()`, não coleta `ram_swap`, e o parser de expressões aritméticas no firmware (`ui_expression.cpp`) e no simulador (`scripts/preview_layout.py`) aceita apenas uma chave seguida de fatores/offsets numéricos constantes (`chave [*|/ fator] [+|- offset]`).

## Goals / Non-Goals

**Goals:**
- Coletar e transmitir `ram_swap`, `vram_use` (dedicada) e `vram_shared` (GTT) em unidades inteiras canônicas (`MB`).
- Suportar soma/subtração de duas chaves telemetricas com fator/offset opcional no firmware ESP32 e em `scripts/preview_layout.py`, preservando baixo consumo de RAM no ESP32-WROOM-32.
- Entregar o novo layout `layouts/grid_6_320x240/` (`320x240`, 6 gráficos em `2 x 3`) abaixo de `49152` bytes no payload MessagePack.
- Atualizar `layouts/default_240x320/`, `layouts/default_320x240/` e `layouts/grid_320x240/` para exibir a soma `vram_use + vram_shared` e manter previews PNG dentro da pasta de cada layout.

**Non-Goals:**
- Suporte a expressões arbitrárias com parênteses aninhados, mais de duas variáveis ou operadores binários genéricos (`*`, `/`) entre duas chaves dinâmicas.
- Modificar `vulkan_layer/` ou adicionar provedores Nvidia/Intel.

## Decisions

### 1. Separação de memória em `service/` e protocolo canônico
- `CpuTelemetry` recebe `ram_swap_bytes: int = 0`, populado por `LinuxCpuProvider` via `psutil.swap_memory().used` (retornando `0` em falha).
- `GpuTelemetry` mantém `vram_bytes: int = 0` apenas com `mem_info_vram_used` e recebe `vram_shared_bytes: int = 0` com `mem_info_gtt_used`.
- `SerialDevice._format_telemetry_payload()` emite `"ram_swap"`, `"vram_use"` (dedicada) e `"vram_shared"` inteiros em `MB` (`round(bytes / 1024**2)`).

### 2. Extensão leve de `DynamicExpr` para duas chaves (`firmware/` e `preview_layout.py`)
- **Escolha:** Em vez de um parser de AST dinâmico que fragmentaria a DRAM do ESP32, estender `struct DynamicExpr` (`ui_expression.h`) com `String second_key`, `bool has_second_key = false` e `int8_t second_sign = 1`.
- **Sintaxe suportada:**
  - `chaveA + chaveB` ou `chaveA - chaveB`
  - `(chaveA + chaveB) [*|/ fator] [+|- offset]` (ou `(chaveA - chaveB) ...`)
  - Caso contrário, mantém exatamente o comportamento linear existente `chave [*|/ fator] [+|- offset]`.
- **Avaliação:** Em `UIBinding_ApplyData` (`ui_binding_manager.cpp`) e `evaluate_value_expr` (`scripts/preview_layout.py`), se `has_second_key` for verdadeiro, combina `base = float(doc[key]) + second_sign * float(doc[second_key])` (só atualiza quando ambas as chaves estiverem presentes/não nulas) e aplica `(base * scale + offset)`. Funciona tanto em `label` quanto em séries de `chart`/`chart_multi`.
- **Alternativa descartada:** Criar campo redundante `vram_total` no pacote serial `data` — rejeitada para atender ao pedido de mudança semântica limpa do `vram_use` e reaproveitamento de adição na camada de apresentação.

### 3. Geometria do novo layout `layouts/grid_6_320x240/layout.yml` (`320 x 240 px`)
- **Grade `2 x 3`:** `8 px` margem lateral, `16 px` calha central, `7–8 px` margens topo/fundo e `12 px` de respiro entre linhas (`card_y = 4`, `83`, `162`), resultando em 6 cards uniformes:
  - Coluna esquerda (`CPU`, `RAM GB`, `NET Mbps`): `x = 8..151`
  - Coluna direita (`GPU`, `VRAM GB`, `FPS`): `x = 168..311`
- **Interior de cada card (`w = 144 px`):**
  - **Título:** posicionado no topo esquerdo **acima** do gráfico (`roboto_bold_14` `#FFFFFF`, com unidade `GB` / `Mbps` ao lado em `roboto_medium_12` `#B0BEC5`, mesmo estilo das unidades das legendas), sem tarja ou sobreposição sobre as curvas.
  - **Gráfico:** `w = 144, h = 40` (`top = card_y + 16`), deixando `3 px` de folga abaixo do título e `4 px` acima da legenda.
  - **Tipo e escala dos gráficos (decisão explícita do usuário):**
    - `CPU` e `GPU`: `type: chart_multi` com séries explícitas (`0..100` em uso `%` e temperatura `°C`).
    - `RAM GB`, `VRAM GB`, `NET Mbps` e `FPS`: `type: chart` (`auto_scale: true, y_min: 0` em eixo compartilhado para comparação proporcional direta).
  - **Linha de legenda (`val y = card_y + 57`):** 2 pares horizontais (`dot 6x6` + valor `#FFFFFF` `roboto_bold_14` alinhado à direita + rótulo `#B0BEC5` `roboto_medium_12` à esquerda):
    - `CPU`: `%` (`cpu_use`, `#ED1C24`) | `°C` (`cpu_temp`, `#969797`)
    - `GPU`: `%` (`gpu_use`, `#ED1C24`) | `°C` (`gpu_temp`, `#969797`)
    - `RAM GB`: `Now` (`ram_use / 1024`, `#FFFFFF`) | `Swp` (`ram_swap / 1024`, `#FF4D4D`)
    - `VRAM GB`: `Now` (`vram_use / 1024`, `#FFFFFF`) | `Shr` (`vram_shared / 1024`, `#FF4D4D`)
    - `NET Mbps`: unidade `Mbps` fixa no título (`NET` + `Mbps`, padrão uniforme com `RAM GB` e `VRAM GB`), com `Dn` (`"net_down * 0.008192"`, `"%.1f"`, `#ED1C24`) e `Up` (`"net_up * 0.008192"`, `"%.1f"`, `#FFFFFF`) comportando até `999.9` dos dois lados sem alternância condicional, mantendo `net_chart` contínuo em `KB/s`.
    - `FPS`: `Now` (`fps_out`, `#ED1C24`) | `Min` (`fps_out_min`, `#FF4D4D`)

### 4. Atualização dos layouts existentes e previews por pasta
- `layouts/default_240x320/layout.yml`, `layouts/default_320x240/layout.yml` e `layouts/grid_320x240/layout.yml`: rótulos de VRAM atualizados para `value: "(vram_use + vram_shared) / 1024"` e séries de VRAM nos gráficos para `value: "vram_use + vram_shared"`, mantendo inalteradas as unidades existentes de `NET` nesses layouts.
- Previews salvos dentro da respectiva pasta (`preview.png` / `preview_nofg.png`) em todos os 4 layouts.

## Risks / Trade-offs

- **Necessidade de reflashear o firmware ESP32-2432S028** → **Mitigation:** Incluir build PlatformIO (`pio run`) e verificação no display nas tarefas; sem flash do firmware atualizado, os layouts existentes com `"(vram_use + vram_shared) / 1024"` não conseguiriam somar as duas chaves no hardware real.
- **Heap LVGL com `6` gráficos simultâneos (`LV_MEM_SIZE = 48 KB`)** → **Mitigation:** Usar apenas `12` séries no total (menos que as `14` de `grid_320x240`), `charset: "numeric"` para valores e validar o `layout_ack` no dispositivo.
- **Largura horizontal em `RAM (GB)`, `VRAM (GB)` e `NET (MB/s)` na linha única de `144 px`** → **Mitigation:** Medir larguras em pixels via Pillow antes de fixar coordenadas e inspecionar visualmente `preview.png` (inclusive teste de estresse com `>= 10.0 GB`, `>= 100.0 MB/s` e `>= 100 FPS`).
