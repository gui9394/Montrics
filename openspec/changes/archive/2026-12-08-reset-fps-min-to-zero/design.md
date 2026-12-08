## Context

Hoje o valor `-1` é usado em três camadas quando não há medição ativa de 1% low:
1. `service/hardware_monitor/frame/core.py` define `fps_app_min: int = -1` e `fps_out_min: int = -1` na dataclass `FrameTelemetry`.
2. `service/hardware_monitor/frame/vulkan_layer.py` inicializa `self.fps_app_min = -1` e `self.fps_out_min = -1`, usa `-1` como default ao ler `data.get(...)` no loop UDP e redefine ambos para `-1` em `_check_timeout_locked()` após `2.0s` sem pacotes.
3. `vulkan_layer/vk_montrics_layer.c` inicializa `current_fps_app_min = -1` e `current_fps_out_min = -1`, usando `(current_fps_app_min >= 0) ? current_fps_app_min : current_fps_out_min` em `send_telemetry_locked()` para detectar se um mínimo independente de aplicação já existe.

Todos os layouts (`default_240x320`, `default_320x240`, `grid_320x240`, `grid_6_320x240`) exibem `fps_out_min` com formato inteiro (`"%d"`). Com `0` substituindo `-1` na origem (camada C + daemon Python), todos os layouts passam a mostrar `0` de forma uniforme sem precisar reescrever templates YAML nem adicionar regras especiais no firmware ESP32.

## Goals / Non-Goals

- **Goals:**
  - Garantir `fps_app_min == 0` e `fps_out_min == 0` no estado inicial, após timeout de inatividade e na ausência de campo no payload UDP.
  - Garantir que `VulkanFrameMonitor` aplique `max(0, int(...))` ao ler `fps_app_min` e `fps_out_min` do JSON UDP para proteger o daemon mesmo contra payloads antigos ou malformados.
  - Eliminar o sentinela `-1` de `vulkan_layer/vk_montrics_layer.c` mantendo intacta a lógica de fallback entre `fps_app_min` e `fps_out_min`.
- **Non-Goals:**
  - Alterar o cálculo de 1% low (`calc_1pct_low`) ou os limiares de histerese do Frame Generation.
  - Modificar os layouts YAML ou o firmware C++ do ESP32.

## Decisions

- **Sinalização explícita na camada Vulkan em C (`has_fps_app_min`):**
  Em `vulkan_layer/vk_montrics_layer.c`, substituir `current_fps_app_min = -1` / `current_fps_out_min = -1` por `0` e introduzir `static bool has_fps_app_min = false;`, ativada quando `current_fg_active` calcula `current_fps_app_min = calc_1pct_low(...)` e desativada quando FG está inativo ou sem amostras de `app` (casos em que `current_fps_app_min` recebe `current_fps_out_min`). Assim `send_telemetry_locked()` decide o fallback por `!has_fps_app_min` em vez de depender de `< 0`, evitando confundir um eventual 1% low igual a `0` com "não calculado", além de garantir valores `>= 0` antes de formatar o JSON UDP.

- **Sanitização defensiva no `VulkanFrameMonitor` (`max(0, ...)`):**
  Além de trocar os defaults de `-1` para `0` em `__init__`, `_listen_loop` e `_check_timeout_locked`, aplicar `max(0, int(data.get("fps_app_min", 0)))` e `max(0, int(data.get("fps_out_min", 0)))` no parser UDP para que versões antigas da layer já carregadas por jogos em execução não reintroduzam `-1` no display.

- **Consistência na camada base Python (`FrameTelemetry`):**
  Atualizar os defaults da dataclass `FrameTelemetry` em `service/hardware_monitor/frame/core.py` para `0`, mantendo coerência com provedores mock ou futuros provedores de frame.

## Risks / Trade-offs

- **Risco baixo:** Processos Vulkan iniciados antes da reinstalação da `.so` continuarão enviando o valor calculado enquanto ativos; o clamp `max(0, ...)` no daemon mitiga qualquer `-1` residual imediatamente.
- **Compatibilidade de testes:** Testes unitários existentes em `service/tests/test_vulkan_layer.py` que validavam `-1` como sentinela de estado inicial/timeout precisam ser atualizados para esperar `0`.
