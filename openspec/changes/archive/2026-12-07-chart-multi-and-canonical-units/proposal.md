# Proposal

## Why

Os gráficos dinâmicos do firmware ESP32-2432S028 hoje achatam métricas de faixa baixa ou decimal (como clocks e memória) por herdarem um limite superior padrão fixo (`144` / piso `60` em `auto_scale`), truncarem valores para `int` no gráfico e obrigarem widgets separados quando métricas de grandezas distintas compartilham o mesmo bloco. Além disso, a conversão de unidades acoplada ao daemon gera divergência entre `config.toml` e rótulos estáticos dos layouts padrão (`GHz`/`MHz`/`GB`).

## What Changes

- **Protocolo serial canônico no daemon (`service/`):** **BREAKING** — O pacote `data` passa a emitir sempre unidades base inteiras sem conversão configurável: `cpu_clock` e `gpu_clock` em `MHz` (`int`), `ram_use` e `vram_use` em `MB` (`int`, MiB arredondado a partir de bytes) e `cpu_temp` e `gpu_temp` em `°C` (`int`).
- **Remoção de opções de unidade no `config.toml` (`daemon-config`):** **BREAKING** — Remoção dos campos `temp_unit`, `mem_unit` e `freq_unit` de `DaemonConfig` e da lógica de conversão em `SerialDevice`, ignorando com segurança chaves legadas caso existam em arquivos antigos.
- **Expressões aritméticas lineares na exibição de layouts:** Extensão de `UI_ParseExpression` / `UI_Binding` no firmware e no simulador `scripts/preview_layout.py` para avaliar expressões lineares simples em `value` (`chave [*|/ fator] [+|- offset]`, compiladas na carga do layout), permitindo converter na exibição (ex.: `"cpu_clock / 1000"` para `GHz`, `"ram_use / 1024"` para `GB`, `"cpu_temp * 1.8 + 32"` para `°F`).
- **Dois tipos de gráfico com normalização interna `[0..1000]` no LVGL:**
  - `type: chart`: Mantém escala compartilhada no nível do widget (`auto_scale`, `y_min`, `y_max`) para séries comparáveis (ex.: FPS), corrigindo o cálculo de `auto_scale` em ponto flutuante sem piso artificial em `144`/`60` e re-normalizando o histórico quando os limites mudam.
  - `type: chart_multi`: Novo tipo de widget onde não existe `auto_scale`/`y_min`/`y_max` global no gráfico; cada entrada de `series` declara explicitamente seu próprio `auto_scale`, `y_min` e `y_max`, permitindo consolidar métricas heterogêneas em um único objeto `lv_chart`.
- **Atualização dos layouts padrão e ferramentas:** Atualização de `layouts/default_240x320/layout.yml` (consolidando os 4 gráficos sobrepostos de CPU e os 4 de GPU em um `chart_multi` por bloco com faixas e divisores explícitos, além de `fps_chart`), `layouts/default_320x240/layout.yml`, `scripts/preview_layout.py` e `docs/layout.md`.

### Out of Scope

- Conversão de unidades de frametime (`ft_app`, `ft_out`) para inteiros ou alteração do protocolo UDP da camada Vulkan (`vulkan_layer/`).
- Criação de um parser genérico de expressões arbitrárias com parênteses, múltiplas variáveis ou chamadas de função no firmware.
- Adição de eixos visuais ou rótulos de grade desenhados pelo `lv_chart` na tela.
- Refatorações em `HardwareMonitor` / provedores de coleta (`service/hardware_monitor/`), que já reportam MHz, bytes e °C.

## Capabilities

### New Capabilities
- Nenhuma (os comportamentos novos estendem diretamente o motor de layout dinâmico e o protocolo serial já especificados).

### Modified Capabilities
- `daemon-config`: Remoção da configuração e conversão de unidades (`temp_unit`, `mem_unit`, `freq_unit`) em `DaemonConfig`.
- `serial-protocol`: Garantia de unidades base inteiras canônicas (`MHz`, `MB`, `°C`) no payload `data`.
- `dynamic-layout-engine`: Suporte a expressões aritméticas lineares de exibição em `value`, correção da escala dinâmica em `chart`, introdução do widget `chart_multi` com escala individual por série e atualização dos layouts padrão e do `preview_layout.py`.

## Impact

- `service/config/models.py`, `service/config/manager.py`, `service/device/serial_device.py` e suíte `service/tests/`.
- `firmware/ESP32-2432S028/src/ui/ui_expression.{h,cpp}`, `ui_format.{h,cpp}`, `ui_widget_factory.cpp`, `ui_binding_manager.{h,cpp}` (e `scripts/test_sender.py` se enviar payloads de teste).
- `layouts/default_240x320/layout.yml`, `layouts/default_320x240/layout.yml`, `scripts/preview_layout.py` e `docs/layout.md`.
