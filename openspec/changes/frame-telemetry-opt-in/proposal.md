# Proposal

## Why

A camada Vulkan é implícita e global: qualquer aplicativo Vulkan que apresente frames — mesmo sem ser jogo e sem estar em foco — alimenta o monitor `vulkan_frame`, o que produz picos no gráfico de FPS sem nenhum jogo em execução. Além disso, janelas abertas por ociosidade (alt-tab, pause, apresentador esporádico) emitem `fps_out = 0` e um frametime igual ao gap, envenenando o 1% low e a escala automática do gráfico. É necessário restringir a origem da telemetria a processos explicitamente opt-in e descartar medições abertas por descontinuidade de apresentação.

## What Changes

- **BREAKING** — os manifestos `vulkan_layer/montrics_telemetry.json` e `vulkan_layer/montrics_telemetry_32.json` passam de opt-out para opt-in com `enable_environment: {"MONTRICS_LAYER_ENABLE": "1"}` e renomeiam o escape hatch para `disable_environment: {"MONTRICS_LAYER_DISABLE": "1"}`; sem a variável, o loader não carrega a camada.
- `vulkan_layer/install.sh` continua instalando as duas arquiteturas nas duas cópias (host e Steam Flatpak), agora com os manifestos opt-in; a documentação passa a exigir a configuração do ambiente do launcher para gerar métricas.
- A camada passa a descartar a janela corrente quando detecta descontinuidade de apresentação (intervalo acima de 250 ms entre presents/acquires): reinicia a janela em vez de emitir `fps_out = 0` e frametime do gap, e não inclui a amostra do gap no 1% low.
- `README.md` documenta o override do Steam Flatpak (`flatpak override --user --env=MONTRICS_LAYER_ENABLE=1 com.valvesoftware.Steam`), a alternativa por jogo (`MONTRICS_LAYER_ENABLE=1 %command%`) e o escape hatch por jogo.

**Fora de escopo:** gate por `SteamGameId`/marcadores da Valve, PID/`comm` no payload, allow/deny list de processos no daemon, detecção de foco/fullscreen via compositor, mudanças em `service/` ou no firmware, `y_max`/span mínimo no gráfico do firmware, e atribuição de origem entre múltiplos emissores simultâneos.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `vulkan-telemetry-layer`: ativação opt-in do manifesto implícito e descarte de janelas abertas por descontinuidade de apresentação.
- `telemetry-collection`: contrato do monitor `vulkan_frame` quando nenhum processo opt-in apresenta frames — ausência de amostra (não amostra zerada) e `_status.frame = false`, sem `WARNING`.

## Impact

- `vulkan_layer/montrics_telemetry.json`, `vulkan_layer/montrics_telemetry_32.json`: novo `enable_environment`.
- `vulkan_layer/vk_montrics_layer.c`: limiar de descontinuidade e reinício de janela.
- `vulkan_layer/install.sh` e `README.md`: instalação/configuração do ambiente do launcher.
- `~/.local/share/vulkan/implicit_layer.d/` e `~/.var/app/com.valvesoftware.Steam/.local/share/vulkan/implicit_layer.d/`: manifestos reinstalados opt-in.
- Sem mudanças em `service/` e `firmware/`; o daemon continua reportando indisponibilidade e o layout continua exibindo gap.
