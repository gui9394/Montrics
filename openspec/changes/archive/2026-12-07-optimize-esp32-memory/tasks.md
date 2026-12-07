# Tasks

## 1. Eliminação de `g_cached_layout` e `g_latest_data` (`ui_manager` e `packet_dispatcher`)

- [x] 1.1 Remover `g_cached_layout`, `g_has_cached_layout`, `g_latest_data`, `g_has_latest_data` e `UI_RestoreLayout()` de `firmware/ESP32-2432S028/src/ui/ui_manager.h/.cpp` e `comm/packet_dispatcher.cpp`, preservando a árvore LVGL em `UI_Sleep()` e retomando com `lv_obj_invalidate` + `lv_refr_now` em `UI_WakeUp()` / `UI_UpdateData()`, validando compilação com `pio run -d firmware/ESP32-2432S028`.
- [x] 1.2 Atualizar `UI_OnRotationChanged()` em `ui_manager.cpp` para realinhar os filhos da tela ativa via `lv_obj_update_layout(scr)` quando `g_has_layout` estiver ativo (ou redesenhar splash se `g_splash_active`), verificando compilação via `pio run -d firmware/ESP32-2432S028`.

## 2. Ciclo de Vida de Recursos, Fallback de Fonte e Tratamento de OOM

- [x] 2.1 Mover `JsonDocument doc` para fora do loop por byte em `firmware/ESP32-2432S028/src/comm/serial_service.cpp` (reutilizando com `doc.clear()` após cada frame processado), validando compilação sem warnings novos.
- [x] 2.2 Reordenar `UI_DrawSplashScreen()` e `UIWidget_BuildLayout()` para executar `lv_obj_clean(lv_scr_act())` e `UIBinding_Clear()` antes de `UIImage_CleanIcons()` e `UIFont_CleanFonts()`, e atualizar `UIFont_GetByName` (`ui_font_manager.cpp`) para usar `&lv_font_montserrat_10` como fallback seguro em vez de `nullptr`.
- [x] 2.3 Adicionar detecção de falha de alocação (`malloc == nullptr`) em `UIFont_LoadFonts` e `UIImage_CreateFromMsgPack`, abortando limpeza/carga parcial em `UIWidget_BuildLayout()` e enviando `status: "error"` com mensagem descritiva e `free_heap` no `layout_ack` (`packet_dispatcher.cpp`), validando compilação com `pio run -d firmware/ESP32-2432S028`.

## 3. Redução de Alocações em Bindings e Formatação

- [x] 3.1 Substituir `std::vector::erase(begin())` em `ChartScaleTracker` (`ui_binding_manager.h/.cpp`) por buffer circular de capacidade fixa e eliminar alocações desnecessárias de `Arduino String` em `ui_format.cpp` (`{val}` sem alocação extra ou apenas quando necessário), validando compilação com `pio run -d firmware/ESP32-2432S028`.

## 4. Verificação Integrada

- [x] 4.1 Compilar o firmware completo no DevContainer (`podman run ... pio run -d firmware/ESP32-2432S028`) comparando o uso de RAM/Flash antes e depois, executar a suíte Python (`poetry -C service run pytest tests`) e atualizar `firmware/ESP32-2432S028/README.md` se necessário.
- [x] 4.2 Instalar (gravar) o firmware compilado na placa ESP32-2432S028 via USB (`pio run -d firmware/ESP32-2432S028 -t upload`, repassando o dispositivo serial `--device=/dev/ttyUSB0` ao DevContainer/Podman) e confirmar inicialização e exibição no display físico.

## Workflow follow-up

- Após implementar e validar `optimize-esp32-memory`, arquivar as changes concluídas com `/openspec-archive-change`.
