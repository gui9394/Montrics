# Tasks

## 1. Contratos Base (`base.py` e `frame/core.py`)

- [x] 1.1 Adicionar a classe abstrata `ListenerProvider` em `service/hardware_monitor/base.py` com os métodos `open()`, `receive()`, `close()` e `zero_payload()`, verificando a importação do módulo via `pytest`.
- [x] 1.2 Exportar `ListenerProvider` em `service/hardware_monitor/__init__.py` e verificar que a importação `from hardware_monitor import ListenerProvider` funciona sem erros.
- [x] 1.3 Atualizar `FrameMonitor` em `service/hardware_monitor/frame/core.py` para herdar de `ListenerProvider` mantendo `FrameTelemetry` e declarando `receive_telemetry() -> Optional[FrameTelemetry]`, verificando a assinatura abstrata em `pytest`.

## 2. `VulkanFrameMonitor` Puro e Sem Thread (`frame/vulkan_layer.py`)

- [x] 2.1 Remover `threading.Thread`, `threading.Lock`, `self._running`, `start()`, `stop()`, `_listen_loop()`, `_check_timeout_locked()` e `self.last_update` de `VulkanFrameMonitor` em `service/hardware_monitor/frame/vulkan_layer.py`, mantendo apenas configuração de porta e estado de socket (`self.sock = None`), verificando que a instanciação não cria threads nem abre socket.
- [x] 2.2 Implementar `open()` e `close()` em `VulkanFrameMonitor` para criar/vincular (`127.0.0.1:<port>`, `SO_REUSEADDR`, timeout `0.5s`) e fechar o socket UDP com segurança, verificando bind e fechamento em `pytest`.
- [x] 2.3 Extrair e expor `parse_packet(raw_str: str) -> FrameTelemetry` em `VulkanFrameMonitor` (sanitização de vírgula decimal, clamping `>= 0` em `fps_app_min`/`fps_out_min` e fallback de `fg_active`), cobrindo todos os casos em `pytest` sem sockets ou `time.sleep`.
- [x] 2.4 Implementar `receive_telemetry() -> Optional[FrameTelemetry]`, `receive() -> Optional[Dict[str, Any]]` (convertendo `FrameTelemetry` com arredondamento de `ft_app`/`ft_out` para 2 casas) e `zero_payload()` em `VulkanFrameMonitor`, verificando retorno `None` em timeout de socket e retorno populado ao receber datagrama UDP em `pytest`.

## 3. `ListenerSlot` com Thread, Lock e `idle_timeout` (`slots.py` e `hardware_monitor.py`)

- [x] 3.1 Implementar `start()`, `request_stop()` (chamando `provider.close()`) e `join()` em `ListenerSlot` (`service/hardware_monitor/slots.py`) gerenciando a thread daemon `ListenerSlot-<monitor_id>` e chamando `provider.open()` na inicialização, verificando ciclo de vida completo com provider fake em `pytest`.
- [x] 3.2 Implementar o loop `_listen_loop()` e a proteção por `threading.Lock()` em `ListenerSlot` atualizando `_latest_data` e `_last_ok = time.monotonic()` a cada amostra não nula de `provider.receive()`, verificando leitura concorrente thread-safe em `pytest`.
- [x] 3.3 Implementar a expiração silenciosa por `idle_timeout: float = 2.0` em `ListenerSlot.get_telemetry()` usando `time.monotonic()` para retornar `provider.zero_payload()` após `2.0` segundos sem eventos (sem emitir `WARNING`), verificando reset por timeout em `pytest`.
- [x] 3.4 Atualizar `_build_vulkan_frame` em `service/hardware_monitor/hardware_monitor.py` para instanciar `VulkanFrameMonitor(port=port)` dentro de `ListenerSlot(monitor_id, provider, idle_timeout=2.0)` sem `auto_start`, verificando a criação via `HardwareMonitor(DaemonConfig())` em `pytest`.

## 4. Atualização dos Testes e Verificação Final

- [x] 4.1 Refatorar `service/tests/test_vulkan_layer.py` para testar parsing síncrono diretamente em `VulkanFrameMonitor` e testar recepção UDP, timeout de inatividade e concorrência via `ListenerSlot`, executando `make daemon-tests` apenas nesse arquivo para validar.
- [x] 4.2 Adicionar testes unitários dedicados para `ListenerSlot` (ciclo `open`/`receive`/`close`, tratamento de exceções ao parar e `idle_timeout`) em `service/tests/test_monitor_slots.py` e validar com `pytest`.
- [x] 4.3 Executar a suíte completa de testes Python (`make daemon-tests`) e validar as specs OpenSpec (`openspec validate refactor-listener-slot-threading --json`) confirmando ausência de regressões.
