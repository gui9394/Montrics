# Tasks

## 1. Coleta de Swap e separação de VRAM no daemon Python (`service/`)

- [x] 1.1 Adicionar `ram_swap_bytes: int = 0` em `CpuTelemetry` (`service/hardware_monitor/cpu/core.py`) e coletar `psutil.swap_memory().used` em `LinuxCpuProvider` (`service/hardware_monitor/cpu/linux.py`), adicionando testes unitários cobrindo leitura de RAM e Swap.
- [x] 1.2 Adicionar `vram_shared_bytes: int = 0` em `GpuTelemetry` (`service/hardware_monitor/gpu/core.py`) e alterar `AmdLinuxGpuDevice` (`service/hardware_monitor/gpu/linux_amd.py`) para retornar exclusivamente `mem_info_vram_used` em `vram_bytes` e `mem_info_gtt_used` em `vram_shared_bytes`, cobrindo o parsing com testes unitários.
- [x] 1.3 Atualizar `SerialDevice._format_telemetry_payload()` em `service/device/serial_device.py` para emitir `"ram_swap"`, `"vram_use"` (dedicada) e `"vram_shared"` inteiros em `MB`, atualizar `service/tests/test_serial_device.py` e `docs/layout.md`, e verificar aprovação com `poetry -C service run pytest tests`.

## 2. Expressões com adição de duas chaves no firmware e simulador

- [x] 2.1 Estender `DynamicExpr` e `UI_ParseExpression` (`firmware/ESP32-2432S028/src/ui/ui_expression.{h,cpp}`) e `UIBinding_ApplyData` (`firmware/ESP32-2432S028/src/ui/ui_binding_manager.cpp`) para avaliar expressões do tipo `chaveA + chaveB` e `(chaveA + chaveB) [*|/ fator] [+|- offset]` em `label`, `chart` e `chart_multi`, verificando compilação limpa via `pio run` no diretório `firmware/ESP32-2432S028/`.
- [x] 2.2 Estender `scripts/preview_layout.py` (parser/avaliador de expressões, telemetria padrão com `ram_swap` e `vram_shared`, e saída padrão na pasta do layout) e `scripts/test_sender.py`, verificando renderização correta via `pytest` / execução do simulador.

## 3. Novo layout `layouts/grid_6_320x240/` e atualização dos layouts anteriores

- [x] 3.1 Criar `layouts/grid_6_320x240/layout.yml` e copiar fontes para `layouts/grid_6_320x240/fonts/`, implementando os 6 blocos em grade `2 x 3` com títulos acima de gráficos `144 x 40 px` (`CPU` e `GPU` com `chart_multi`; `RAM GB`, `VRAM GB`, `NET Mbps` com `Dn`/`Up` via `* 0.008192` e `FPS` com `chart`), verificando orçamento `<= 49152` bytes em `service/tests/test_serial_device.py` (`pytest`).
- [x] 3.2 Atualizar `layouts/default_240x320/layout.yml`, `layouts/default_320x240/layout.yml` e `layouts/grid_320x240/layout.yml` para usar `"(vram_use + vram_shared) / 1024"` nos rótulos de VRAM e `"vram_use + vram_shared"` nos gráficos, garantindo paridade visual.
- [x] 3.3 Gerar e inspecionar visualmente os previews PNG dentro da pasta de cada um dos 4 layouts (`layouts/grid_6_320x240/`, `layouts/grid_320x240/`, `layouts/default_320x240/` e `layouts/default_240x320/`), incluindo variação `--no-fg` e valores altos (`>= 10.0 GB`, `>= 100 FPS`, `>= 100 Mbps`).

## 4. Validação final, gravação na placa e integração

- [x] 4.1 Executar `poetry -C service run pytest tests`, `pio run -e esp32dev` (`firmware/ESP32-2432S028/`) e `openspec validate --all --strict` verificando aprovação integral sem avisos ou erros.
- [x] 4.2 Gravar o firmware compilado na placa ESP32-2432S028 via `pio run -e esp32dev -t upload` (em `firmware/ESP32-2432S028/`) e validar handshake, `layout_ack` (`status: "ok"`) e renderização dos layouts na tela do dispositivo.
