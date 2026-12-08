# Tasks

## 1. Configuração, provedor de rede e payload canônico (`service/`)

- [x] 1.1 Adicionar `net_interface: List[str] = []` (normalizando string única se necessário) em `service/config/models.py` e adicionar serialização de listas TOML em `ConfigManager.dump_toml` (`service/config/manager.py`), verificando persistência em arquivo novo e carregamento de `config.toml`.
- [x] 1.2 Criar `service/hardware_monitor/net/{__init__.py, core.py, linux.py}` implementando `NetworkTelemetry`, `NetMonitor` e `LinuxNetProvider` via `psutil.net_io_counters(pernic=True)` (somando exclusivamente as interfaces configuradas em `net_interface`, emitindo `WARNING` com as interfaces disponíveis quando `[]` e tratando primeira amostra/resets com taxa `>= 0`).
- [x] 1.3 Integrar `NetMonitor` em `service/hardware_monitor/hardware_monitor.py` e `service/hardware_monitor/__init__.py` e atualizar `SerialDevice._format_telemetry_payload` em `service/device/serial_device.py` para emitir `"net_down"` e `"net_up"` inteiros em `KB/s` (`round(bytes_per_sec / 1024)`).
- [x] 1.4 Adicionar testes unitários (`service/tests/test_net_monitor.py` e `ConfigManager` com listas) cobrindo `net_interface = []` (com aviso e taxa `0`), soma de múltiplas interfaces ignorando `lo`/`docker0`/`tun0` não listadas, interface ausente e reset de contador, e atualizar `service/tests/test_serial_device.py` verificando aprovação completa com `poetry -C service run pytest tests`.

## 2. Layout vertical (`240x320`), simulador e documentação

- [x] 2.1 Atualizar `layouts/default_240x320/layout.yml` ajustando os blocos `CPU` (`h: 72`), `GPU` (`h: 72`) e `FPS` (`h: 72`) com legendas distribuídas uniformemente (`20 px` de passo) e adicionando o quarto bloco `NET` (`h: 58`, `net_chart` em `type: chart` com `auto_scale: true, y_min: 0`, séries `net_up` e `net_down`, título `"NET"` e legendas `"net_down / 1024"` / `"net_up / 1024"` em `MB/s`).
- [x] 2.2 Atualizar `scripts/preview_layout.py` (incluindo `net_down` e `net_up` canônicos em `_build_default_telemetry()`), `scripts/test_sender.py` e `docs/layout.md` (documentando `net_down`, `net_up` em `KB/s` e `net_interface`), renderizando e inspecionando `layouts/default_240x320/layout.yml` via `scripts/preview_layout.py` e validando com `openspec validate add-network-monitor-and-vertical-chart --strict`.
