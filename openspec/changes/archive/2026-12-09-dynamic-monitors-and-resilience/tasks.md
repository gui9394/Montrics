# Tasks

## 1. Configuração YAML e Validação de Monitores (`service/config/`)

- [x] 1.1 Atualizar `DaemonConfig` (`service/config/models.py`) e `ConfigManager` (`service/config/manager.py`) para troca direta de `config.toml` para `~/.config/Montrics/config.yml` usando `yaml.safe_load` padrão, com seções `device`, `hardware` (`poll_interval`, `stale_timeout`) e mapa `monitors` indexado por `id` (gerando o YAML padrão na primeira execução) e validar com testes unitários em `pytest`.
- [x] 1.2 Implementar validação dos identificadores em `monitors` (padrão `[A-Za-z_][A-Za-z0-9_]*`, proibindo `.` e a chave reservada `"type"`, além de verificar `type` registrado) e cobrir casos válidos e inválidos com `pytest`.

## 2. Provedores Desacoplados e Multi-instância (`service/hardware_monitor/`)

- [x] 2.1 Separar o provedor `memory` (`type: memory`, emitindo `use` e `swap` em MB) do provedor de CPU (`type: cpu`, emitindo `use`, `clock`, `temp`) e adaptar a coleta de CPU por `socket_id` usando `psutil.cpu_times(percpu=True)` + `/sys/devices/system/cpu/cpu*/topology/physical_package_id` com estado local por instância, validando cenários multi-socket com mocks em `pytest`.
- [x] 2.2 Adaptar os provedores `amd_gpu` (adicionando `timeout` na chamada opcional `lspci` e retorno canônico em dict), `net` (por instância com `interfaces`, retornando `down`/`up` em KB/s) e `vulkan_frame` (expondo `collect()`/`zero_payload()` e `start()`/`stop()` explícitos) para o contrato composicional `TelemetryProvider`, atualizando e executando `pytest` nos testes de telemetria e rede.

## 3. Camada de Execução, Slots e Resiliência (`HardwareMonitor` e `SerialDevice`)

- [x] 3.1 Implementar `MonitorSlot` (`PollingSlot` com thread daemon *single-flight*, `time.monotonic()`, fallback `zero_payload()` após `stale_timeout` e log único de transição, e `ListenerSlot` para `vulkan_frame`) além de `MonitorRegistry` e agregação aninhada `{ "<id>": { ... } }` em `HardwareMonitor`, verificando isolamento de bloqueio e zeramento por timeout via `threading.Event` em `pytest`.
- [x] 3.2 Atualizar `SerialDevice` (`service/device/serial_device.py`) para empacotar de forma agnóstica `{"type": "data", ...}` a partir do dicionário retornado pelo `HardwareMonitor` e configurar `write_timeout` ao abrir a porta serial, verificando os frames MessagePack e o comportamento de escrita com `pytest`.

## 4. Suporte a Caminhos Aninhados no Firmware ESP32 e Preview

- [x] 4.1 Atualizar `ui_expression.h`, `ui_expression.cpp` e `ui_binding_manager.cpp` em `firmware/ESP32-2432S028/src/ui/` para aceitar `.` em identificadores (`<id>.<prop>`) e resolver chaves aninhadas diretamente sobre `JsonVariantConst` sem alocações temporárias de `String` no hot-path `UIBinding_ApplyData`, verificando a compilação do firmware (`pio run` em `firmware/ESP32-2432S028/`).
- [x] 4.2 Atualizar `scripts/preview_layout.py` para avaliar expressões e condições com caminhos aninhados `<id>.<prop>` (incluindo soma/subtração entre dois caminhos) e adicionar testes correspondentes em `service/tests/test_preview_expressions.py` executando `pytest`.

## 5. Layouts Padrão, `test_sender.py` e Verificação Final

- [x] 5.1 Atualizar os 4 layouts (`layouts/default_320x240/layout.yml`, `layouts/default_240x320/layout.yml`, `layouts/grid_320x240/layout.yml`, `layouts/grid_6_320x240/layout.yml`) e `scripts/test_sender.py` para o schema aninhado (`cpu.*`, `ram.*`, `gpu.*`, `net.*`, `frame.*`), regerando os PNGs de preview via `scripts/preview_layout.py` e validando que cada `layout_config` serializado respeita o limite de `49152` bytes.
- [x] 5.2 Executar a suíte completa de testes Python (`poetry run pytest` em `service/`) e a verificação de build C/C++ do firmware (`pio run` em `firmware/ESP32-2432S028/`) para confirmar integração ponta a ponta sem regressões.
