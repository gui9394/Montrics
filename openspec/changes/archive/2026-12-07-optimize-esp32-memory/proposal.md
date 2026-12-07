# Proposal

## Why

O ESP32-2432S028 (ESP32-WROOM-32) não possui PSRAM e opera com DRAM interna limitada. Atualmente, `ui_manager.cpp` mantém permanentemente em heap uma cópia completa do `JsonDocument` de layout (`g_cached_layout`, incluindo todos os binários de fontes e ícones) além de `g_latest_data`, resultando em duplicação permanente (e triplicação no pico de carga) da memória de layout, somada à instanciação de `JsonDocument` dentro do loop por byte em `serial_service.cpp`, alocações repetidas de `String`/`std::vector` na atualização de bindings e ausência de tratamento explícito de falta de memória ou fallback seguro de fonte. Otimizar o uso e o ciclo de vida da memória aumenta a estabilidade e permite layouts mais ricos com menor fragmentação de heap.

## What Changes

- Eliminar `g_cached_layout` e `g_latest_data` de `ui_manager.cpp`, preservando a árvore de widgets LVGL, fontes e ícones já carregados durante *sleep* (`UI_Sleep` / `UI_WakeUp`) e realinhando os widgets na mudança de rotação (`UI_OnRotationChanged`) sem reconstruir o layout a partir de um `JsonDocument` duplicado.
- Mover `JsonDocument doc` para fora do loop por byte em `serial_service.cpp`, reutilizando uma única instância com `clear()` após cada frame processado.
- Limpar a árvore LVGL (`lv_obj_clean`) antes de liberar ícones e fontes em `UIWidget_BuildLayout`, validar falhas de alocação (`malloc == nullptr`) em `ui_font_manager.cpp` e `ui_image_manager.cpp` propagando erro para o `layout_ack`, e usar `&lv_font_montserrat_10` como fallback seguro quando nenhuma fonte dinâmica estiver carregada.
- Substituir realocações frequentes de `std::vector::erase(begin())` em `ChartScaleTracker` por buffer circular/capacidade fixa e reduzir alocações temporárias de `Arduino String` em `ui_format.cpp`.

## Capabilities

### New Capabilities

### Modified Capabilities
- `serial-protocol`: manter a restauração instantânea da UI após *sleep* e na rotação dinâmica sem exigir recarga de layout pelo host nem cópia duplicada em RAM, e reportar falha explícita em `layout_ack` quando houver erro de alocação de recursos.
- `dynamic-layout-engine`: garantir fallback seguro de fonte padrão embutida quando um layout não carregar fontes dinâmicas e liberar objetos LVGL em ordem segura antes de desalocar fontes/ícones.

## Impact

- **Firmware ESP32 (`firmware/ESP32-2432S028/src/`):** `comm/serial_service.cpp`, `comm/packet_dispatcher.cpp`, `ui/ui_manager.cpp`, `ui/ui_widget_factory.cpp`, `ui/ui_font_manager.cpp`, `ui/ui_image_manager.cpp`, `ui/ui_binding_manager.h/.cpp` e `ui/ui_format.cpp`.
- **Compilação e testes:** validação via `pio run -d firmware/ESP32-2432S028` e gravação (`-t upload`) na placa ESP32-2432S028 dentro do DevContainer (incluindo comparação de uso estático de RAM/Flash e verificação de protocolo com `service/tests/`).
- **Fora de escopo:** alterações no protocolo binário MessagePack no daemon Python, mudança na estrutura dos arquivos `layout.yml`, suporte a PSRAM externa ou otimizações no código da Vulkan Layer.
