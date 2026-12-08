## Why

Quando nenhum jogo ou aplicativo Vulkan ativo está enviando telemetria de quadros, ou quando a janela de métricas sofre timeout por inatividade, o bloco `FPS` de todos os layouts exibe `-1` na métrica mínima (`Min` / `fps_out_min` e `fps_app_min`) em vez de `0`. Esse comportamento ocorre porque tanto o daemon em Python quanto a camada Vulkan em C inicializam e redefinem `fps_app_min` e `fps_out_min` usando `-1` como sentinela interna, vazando um valor negativo para o protocolo serial e para a UI do display.

## What Changes

- Alterar o estado padrão de `FrameTelemetry` em `service/hardware_monitor/frame/core.py` para inicializar `fps_app_min` e `fps_out_min` em `0` (em vez de `-1`).
- Alterar `VulkanFrameMonitor` em `service/hardware_monitor/frame/vulkan_layer.py` para inicializar, assumir como fallback de campos ausentes/negativos no payload UDP e redefinir no timeout de inatividade (`> 2,0s`) `fps_app_min` e `fps_out_min` para `0`.
- Alterar a camada Vulkan em C (`vulkan_layer/vk_montrics_layer.c`) para inicializar `current_fps_app_min` e `current_fps_out_min` em `0`, substituir o uso do sentinela `-1` em `send_telemetry_locked` por controle explícito de disponibilidade (`bool` ou estado de `current_fg_active`) e garantir que valores emitidos em UDP para `fps_app_min` e `fps_out_min` sejam sempre `>= 0`.
- Atualizar a suíte de testes em `service/tests/test_vulkan_layer.py` e validar compilação/instalação da camada C.

## Out of Scope

- Alterações nos arquivos YAML de layout (`layouts/*/layout.yml`) ou na lógica de renderização/ocultação condicional do firmware ESP32 (`firmware/ESP32-2432S028/`).
- Ocultação automática da legenda `Min` quando o jogo está inativo ou mudança no formato `fps_out_min` / `fps_app_min` no protocolo serial (`MessagePack`).

## Capabilities

### Modified Capabilities
- `telemetry-collection`: Substituir o valor inicial, fallback e reset de timeout de `fps_app_min` e `fps_out_min` de `-1` para `0` (clamp `>= 0`).
- `vulkan-telemetry-layer`: Garantir inicialização e emissão não negativa (`>= 0`) de `fps_app_min` e `fps_out_min` na camada C, eliminando o sentinela `-1`.

## Impact

- Daemon Python: `service/hardware_monitor/frame/core.py`, `service/hardware_monitor/frame/vulkan_layer.py`, `service/tests/test_vulkan_layer.py`.
- Camada Vulkan (C, 32/64 bits): `vulkan_layer/vk_montrics_layer.c` (requer rebuild e reinstalação nos caminhos de implicit layer via `Makefile`).
- Firmware ESP32 e layouts: nenhum impacto estrutural; apenas passam a receber `0` em vez de `-1` quando não há jogo ativo.
