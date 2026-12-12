# Tasks

## 1. Manifestos opt-in e documentação de ativação

- [x] 1.1 Adicionar `enable_environment: {"MONTRICS_LAYER_ENABLE": "1"}` e renomear o escape hatch para `MONTRICS_LAYER_DISABLE` em `disable_environment` nos arquivos `vulkan_layer/montrics_telemetry.json` e `vulkan_layer/montrics_telemetry_32.json`; verificar com `jq -e '.layer.enable_environment.MONTRICS_LAYER_ENABLE == "1" and .layer.disable_environment.MONTRICS_LAYER_DISABLE == "1"'` nos dois arquivos.
- [x] 1.2 Atualizar `README.md` com o opt-in (override do Steam Flatpak, `MONTRICS_LAYER_ENABLE=1 %command%` para outros launchers, escape hatch `MONTRICS_LAYER_DISABLE=1` e necessidade de reiniciar o Steam); verificar executando os comandos documentados em um shell.
- [x] 1.3 Instalar os manifestos com `./vulkan_layer/install.sh --install-only` e verificar com `diff` que `~/.local/share/vulkan/implicit_layer.d/` e `~/.var/app/com.valvesoftware.Steam/.local/share/vulkan/implicit_layer.d/` contêm os JSONs opt-in de 64 e 32 bits.
- [x] 1.4 Verificar o gate do loader com um cliente Vulkan de teste (ex.: `vkcube` ou um jogo): sem `MONTRICS_LAYER_ENABLE=1`, o gráfico permanece em gap; com `MONTRICS_LAYER_ENABLE=1`, os pacotes chegam e o gráfico é preenchido.

## 2. Descarte de descontinuidade na camada

- [x] 2.1 Implementar `IDLE_GAP_RESET_MS` (250 ms) e o reinício da janela em `vulkan_layer/vk_montrics_layer.c` (`my_vkQueuePresentKHR`) quando o delta entre presents exceder o limiar, sem emitir a janela descartada nem adicionar a amostra do gap ao 1% low; aplicar a mesma guarda em `record_app_frame`.
- [x] 2.2 Verificar a compilação com `make vulkan-layer-build` (ou `./vulkan_layer/install.sh --build-only`), confirmando as `.so` de 64 e 32 bits sem erros.
- [x] 2.3 Reinstalar com `make vulkan-layer-install` e verificar com `sha256sum` que as `.so` instaladas nas duas cópias correspondem às compiladas.
- [x] 2.4 Verificar o comportamento com `MONTRICS_LAYER_DEBUG=1` em um cliente Vulkan: após alt-tab/pause de 5 s, confirmar no `~/montrics_layer.log` que nenhum pacote traz `fps_out = 0` com frametime ocioso e que a retomada emite apenas frames contínuos.

## 3. Integração e aceitação

- [x] 3.1 Configurar `flatpak override --user --env=MONTRICS_LAYER_ENABLE=1 com.valvesoftware.Steam`, reiniciar o Steam e verificar: Steam aberto sem jogo → gráfico em gap (`_status.frame = false`); jogo aberto → métricas nas séries `fps_out`/`fps_out_min`; alt-tab/pause → sem ponto isolado de 0 fps.
- [x] 3.2 Verificar o escape hatch por jogo com `MONTRICS_LAYER_DISABLE=1 %command%` em um jogo, confirmando que aquele jogo não gera métricas.
- [x] 3.3 Executar `openspec validate frame-telemetry-opt-in --strict` e `make check` (testes do daemon, builds e validação de specs), confirmando execução verde.

## Workflow follow-up

- Arquivar a mudança após implementação e verificação completas.
