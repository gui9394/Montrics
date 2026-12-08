# Proposal

## Why

O layout atual em grade (`grid_320x240`) agrupa 4 blocos misturando métricas de clock e memória com CPU/GPU, além de o daemon somar VRAM dedicada e compartilhada (GTT) em `vram_use` e não coletar uso de swap da RAM. Separar a telemetria de swap (`ram_swap`) e VRAM dedicada/compartilhada (`vram_use` / `vram_shared`), estender expressões de exibição para somar duas chaves nos layouts anteriores e criar um novo layout `2 x 3` com 6 gráficos enxutos (`CPU`, `GPU`, `RAM`, `VRAM`, `NET`, `FPS`) entrega leitura mais direta e especializada no display `320x240`.

## What Changes

- **Coleta e protocolo de memória expandidos (`service/`, `telemetry-collection`, `serial-protocol`):**
  - `LinuxCpuProvider` passa a coletar uso de swap (`psutil.swap_memory().used` -> `ram_swap_bytes`) e `SerialDevice._format_telemetry_payload()` passa a emitir `"ram_swap"` inteiro em `MB`.
  - **BREAKING:** `AmdLinuxGpuDevice` passa a reportar exclusivamente a VRAM dedicada (`mem_info_vram_used`) em `vram_bytes` (`"vram_use"` em `MB`) e expõe separadamente a memória compartilhada/GTT (`mem_info_gtt_used`) em `vram_shared_bytes` (`"vram_shared"` em `MB`).
- **Expressões com adição de múltiplas chaves no motor de UI (`firmware/`, `scripts/preview_layout.py`, `dynamic-layout-engine`):**
  - Estender `UI_ParseExpression` / `UIBinding_ApplyData` (C++ no firmware ESP32) e `parse_linear_expr` / `evaluate_value_expr` (`scripts/preview_layout.py`) para suportar adição entre chaves de telemetria (ex.: `"vram_use + vram_shared"` e `"(vram_use + vram_shared) / 1024"`) em `label` e em séries de `chart`/`chart_multi`.
- **Novo layout horizontal em grade `2 x 3` (`layouts/grid_6_320x240/`):**
  - Criar pasta autocontida `layouts/grid_6_320x240/` (`layout.yml`, `fonts/`, `preview.png`, `preview_nofg.png`) para tela `320 x 240 px` com 6 blocos (`144 x 72 px`):
    - Coluna esquerda: `CPU` (`chart_multi`: `cpu_use`, `cpu_temp`), `RAM GB` (`chart`: `ram_use` -> `Now`, `ram_swap` -> `Swp`), `NET Mbps` (`chart`: `net_down` -> `Dn`, `net_up` -> `Up` em `Mbps` fixo via `0.008192`).
    - Coluna direita: `GPU` (`chart_multi`: `gpu_use`, `gpu_temp`), `VRAM GB` (`chart`: `vram_use` -> `Now`, `vram_shared` -> `Shr`), `FPS` (`chart`: `fps_out` -> `Now`, `fps_out_min` -> `Min`).
- **Atualização dos layouts existentes + previews locais:**
  - Atualizar `layouts/default_240x320/layout.yml`, `layouts/default_320x240/layout.yml` e `layouts/grid_320x240/layout.yml` para exibir a soma `vram_use + vram_shared` (e `(vram_use + vram_shared) / 1024` onde exibido em GB), mantendo o comportamento visual anterior apesar da separação no protocolo.
  - Gerar e manter as imagens de prévia PNG diretamente dentro da pasta de cada layout (`layouts/default_240x320/`, `layouts/default_320x240/`, `layouts/grid_320x240/` e `layouts/grid_6_320x240/`).

### Out of Scope
- Alterar a layer Vulkan (`vulkan_layer/`) ou as métricas `fps_*`/`ft_*`.
- Alterar o monitor de rede (`NetMonitor`/`LinuxNetProvider`) ou adicionar suporte a GPUs Nvidia/Intel.
- Adicionar novas métricas além de `ram_swap` e `vram_shared` (ex.: frequências ou temperaturas de memória/swap, barra percentual de swap).
- Adicionar interface web/REST ou suporte a PSRAM no firmware.

## Capabilities

### New Capabilities
- *(nenhuma)*

### Modified Capabilities
- `telemetry-collection`: adicionar coleta de uso de swap (`ram_swap_bytes`) no `LinuxCpuProvider` e separar coleta de VRAM dedicada (`vram_bytes` de `mem_info_vram_used`) e memória compartilhada GTT (`vram_shared_bytes` de `mem_info_gtt_used`) no `AmdLinuxGpuDevice`.
- `serial-protocol`: alterar semântica de `vram_use` no pacote `data` para VRAM dedicada (`MB`) e adicionar os campos inteiros canônicos `ram_swap` e `vram_shared` (`MB`).
- `dynamic-layout-engine`: adicionar suporte a expressões de soma entre duas chaves (`chaveA + chaveB` e `(chaveA + chaveB) [*|/ fator] [+|- offset]`) no firmware e simulador, especificar o novo layout `layouts/grid_6_320x240/` com seus previews locais e atualizar os layouts existentes para somar `vram_use + vram_shared` na exibição (com previews dentro de cada pasta de layout).

## Impact

- **Python (`service/`):** `service/hardware_monitor/cpu/{core,linux}.py`, `service/hardware_monitor/gpu/{core,linux_amd}.py`, `service/device/serial_device.py`, `service/tests/test_serial_device.py` e novos/atualizados testes de coleta CPU/RAM/GPU.
- **Firmware C++ (`firmware/ESP32-2432S028/`):** `src/ui/ui_expression.h`, `src/ui/ui_expression.cpp`, `src/ui/ui_binding_manager.cpp` (necessita recompilação via PlatformIO e flash no ESP32 para suportar soma de duas chaves).
- **Layouts e ferramentas:** `layouts/grid_6_320x240/`, `layouts/{default_240x320,default_320x240,grid_320x240}/layout.yml`, previews PNG em cada pasta, `scripts/preview_layout.py`, `scripts/test_sender.py`, `docs/layout.md`.
