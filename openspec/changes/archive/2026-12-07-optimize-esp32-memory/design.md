# Design

## Context

Veja `proposal.md` para motivação e escopo. O ESP32-2432S028 (ESP32-WROOM-32, sem PSRAM) possui ~327 KB de DRAM total (dos quais ~85 KB já estão ocupados por BSS/Data estático, incluindo `LV_MEM_SIZE = 48 KB`, além de `16 KB` do buffer RX da `Serial` e `48 KB` do `rxBuffer` de `FrameCodec`).

Atualmente:
- `ui_manager.cpp` mantém `g_cached_layout` (`JsonDocument` inteiro do último `layout_config`, incluindo todos os blobs binários de fontes e ícones) e `g_latest_data` (`JsonDocument` inteiro do último `data`).
- `UI_Sleep()` limpa a GRAM física (`tft.fillScreen`) e marca `g_has_layout = false`, mantendo os widgets LVGL vivos na tela, mas forçando `UI_RestoreLayout()` a destruir e reconstruir tudo do zero a partir de `g_cached_layout` ao acordar.
- `serial_service.cpp` instancia `JsonDocument doc;` dentro do `while (Serial.available() > 0)` (a cada byte recebido).
- `UIWidget_BuildLayout` chama `UIImage_CleanIcons()` e `UIFont_CleanFonts()` antes de `lv_obj_clean(scr)`.

## Goals / Non-Goals

**Goals:**
- Eliminar permanentemente `g_cached_layout` e `g_latest_data` (~25–50+ KB de DRAM economizados no pico e em repouso, eliminando triplicação dos binários de fontes/ícones).
- Evitar reconstrução de widgets no ciclo *sleep/wake* e rotação dinâmica mantendo o estado visual íntegro e seguro.
- Reduzir alocações transitórias e fragmentação de heap em `serial_service.cpp`, `ui_binding_manager.cpp` e `ui_format.cpp`.
- Garantir ordem segura de liberação (`lv_obj_clean` antes de liberar fontes/ícones), fallback de fonte não-nulo e reporte explícito de OOM no `layout_ack`.

**Non-Goals:**
- Não alterar o protocolo MessagePack no host (`serial_device.py`) nem o limite `RX_BUFFER_SIZE = 49152` de `frame_codec.cpp`.
- Não eliminar o `rxBuffer` estático de `48 KB` em `frame_codec.cpp`, pois alocá-lo e liberá-lo dinamicamente causaria fragmentação severa de heap contíguo.

## Decisions

1. **Remoção de `g_cached_layout` e `g_latest_data` (`ui_manager.cpp`):**
   - **Escolha:** Manter um único estado booleano `g_has_layout` representando se uma árvore de layout válida reside no LVGL (além de `g_is_sleeping` e `g_splash_active`).
   - **Ciclo `UI_Sleep()` / `UI_WakeUp()`:** Ao entrar em *sleep*, desligar backlight e limpar a GRAM do hardware (`DisplayDriver_ClearScreen()`), preservando os widgets LVGL, `g_dynamic_fonts`, `g_dynamic_icons` e `g_bindings` intactos na memória (sem apagar nem reconstruir). Ao receber `wake` ou `data` enquanto dormindo com `g_has_layout == true`: se foi `wake` sem `data`, reativar backlight e chamar `lv_obj_invalidate(lv_scr_act())` + `lv_refr_now(NULL)`; se foi `data`, aplicar os novos valores via `UIBinding_ApplyData(doc)`, invalidar/renderizar e ligar o backlight. Caso `!g_has_layout` (ex.: após boot/splash expirado), responder com `PacketDispatcher_SendDeviceInfo()` como já ocorre hoje para o host enviar o layout.
   - **Ciclo `UI_OnRotationChanged()`:** Se `g_splash_active`, redesenhar a splash como hoje. Se `g_has_layout`, chamar `lv_obj_update_layout(scr)` para recalcular alinhamentos dos filhos nas novas dimensões `hor_res`/`ver_res`, invalidar a tela (`lv_obj_invalidate(scr)`) e forçar `lv_refr_now(NULL)` — sem destruir nem recriar widgets/fontes/ícones. Se `!g_has_layout` e `!g_splash_active` (dormindo após splash), manter tela limpa.
   - **Alternativa considerada:** Guardar apenas os bytes crus de MessagePack compactado (`uint8_t*`) para re-parsear em `UI_RestoreLayout()`. Rejeitada porque ainda reteria até ~48 KB extras em RAM sem necessidade, já que os objetos LVGL permanecem íntegros durante `UI_Sleep()`.

2. **Reutilização de `JsonDocument` fora do loop por byte (`serial_service.cpp`):**
   - **Escolha:** Declarar `static JsonDocument doc;` (ou fora do `while (Serial.available() > 0)` dentro de `SerialService_Update()`) e chamar `doc.clear()` após `PacketDispatcher_ProcessDoc(doc)` quando `FrameCodec_ProcessByte` retornar `true`.

3. **Ordem segura de limpeza e checagem de OOM (`ui_widget_factory.cpp`, `ui_font_manager.cpp`, `ui_image_manager.cpp`, `packet_dispatcher.cpp`):**
   - **Escolha:** Em `UIWidget_BuildLayout` e `UI_DrawSplashScreen`, chamar `lv_obj_clean(lv_scr_act())` e `UIBinding_Clear()` **antes** de `UIImage_CleanIcons()` e `UIFont_CleanFonts()`, evitando que objetos LVGL apontem momentaneamente para fontes/imagens já liberadas.
   - **Propagação de erro de alocação:** `UIFont_LoadFonts` passa a retornar `bool` (`false` se `malloc` falhar para `glyphs`, `bitmap_data` ou `DynamicFontInfo` quando o item tiver blobs válidos) e `UIImage_CreateFromMsgPack` sinaliza falha via parâmetro/retorno quando `malloc` falhar em um ícone com dados válidos. Em `UIWidget_BuildLayout`, se houver falha de alocação, limpar tudo e retornar `false`, enviando `"Out of memory while loading layout"` no `layout_ack`.
   - **Fallback seguro de fonte:** Em `UIFont_GetByName`, quando `g_dynamic_fonts` estiver vazio ou nenhuma fonte dinâmica corresponder (incluindo menção a fontes bloqueadas sem alternativa dinâmica), retornar `&lv_font_montserrat_10` em vez de `nullptr`.

4. **Redução de alocações em `ui_binding_manager` e `ui_format`:**
   - **Escolha:** Em `ChartScaleTracker`, substituir `std::vector<int> history` + `erase(history.begin())` por buffer circular pré-alocado (`history` com tamanho fixo `cap = points * 2`, `head` e `count` ou alocação única com `assign` sem deslocamento de memória). Em `ui_format.cpp`, passar `const char*` (ou usar `const char*` no `DynamicBinding` / checar `format.c_str()` com `strstr` sem construir `String res` no caminho `%d`/`%f`/`%s`, alocando apenas quando `{val}` for usado).

## Risks / Trade-offs

- **Risco:** Ao sair de `UI_Sleep()` diretamente via `wake` (sem `data`), os valores exibidos até o próximo pacote `data` são os últimos presentes nos widgets antes de dormir. → **Mitigação:** Em operação normal o host envia `data` periodicamente (a cada `device_poll_interval`), atualizando os valores imediatamente; caso `UI_Sleep()` ocorra por desconexão do host, quando o host reconecta ele reenvia `layout_config` novo que reconstrói a tela zerada.
- **Risco:** Se o usuário trocar a orientação de `320x240` para `240x320` em tempo de execução sem enviar um novo `layout_config`, `lv_obj_update_layout` ajusta âncoras, mas coordenadas absolutas projetadas para 320px de largura podem sair da tela até um layout portrait ser enviado. → **Mitigação:** O daemon envia `config` (rotação) antes de `layout_config` no handshake; o realinhamento mantém estabilidade e zero crash sem precisar de `g_cached_layout`.
