# Tasks

## 1. Limpeza de Dependência Ociosa (`fastapi`)

- [x] 1.1 Remover `"fastapi>=0.110.0"` de `service/pyproject.toml`, atualizar `service/poetry.lock` (e recriar/reparar ambiente Python se necessário) e verificar com `grep` e execução da suíte `pytest` que nenhuma referência ou import de `fastapi` existe no código e os testes passam.

## 2. Hardening do Protocolo Serial no Host (`service/device/serial_device.py`)

- [x] 2.1 Proteger `decode_frame` contra exceções de `msgpack.unpackb` (`UnpackException` / `ValueError`) durante ruído ou mismatch de baud rate, verificando com teste unitário em `service/tests/test_serial_device.py`.
- [x] 2.2 Exigir confirmação de `device_info` válido no handshake antes de enviar `config` e `layout_config`, fechando e resetando a porta em caso de falha após o fallback `460800 -> 115200` bps, e garantir em teste que `device_serial_port` vazio não tenta abrir ou sondar outras portas.
- [x] 2.3 Validar tamanho máximo do payload de `layout_config` contra `MAX_FIRMWARE_RX_BYTES = 49152` antes da transmissão serial e verificar comportamento de bloqueio/erro via teste unitário em `service/tests/test_serial_device.py`.

## 3. Configuração de `frame_source` e Thread-Safety (`service/config/` e `service/hardware_monitor/`)

- [x] 3.1 Adicionar campo `frame_source: str = "vulkan"` em `DaemonConfig` (`service/config/models.py`) e selecionar `VulkanFrameMonitor` ou `MangoHudFrameMonitor` no `HardwareMonitor` (`service/hardware_monitor/hardware_monitor.py`), garantindo `self.frame.stop()` em `HardwareMonitor.stop()` e cobrindo com testes unitários.
- [x] 3.2 Adicionar `threading.Lock` protegendo leitura, escrita e `_check_timeout()` em `VulkanFrameMonitor` (`service/hardware_monitor/frame/vulkan_layer.py`) e `MangoHudFrameMonitor` (`service/hardware_monitor/frame/mangohud.py`), validando com `pytest service/tests/test_vulkan_layer.py service/tests/test_mangohud.py`.

## 4. Remoção de I/O Síncrono na Vulkan Layer (`vulkan_layer/vk_montrics_layer.c`)

- [x] 4.1 Condicionar `log_msg()` em `vulkan_layer/vk_montrics_layer.c` à variável de ambiente `MONTRICS_LAYER_DEBUG=1` e remover a chamada de escrita em arquivo de dentro da seção crítica (`g_telemetry_mutex`) em `my_vkQueuePresentKHR`.
- [x] 4.2 Compilar `vulkan_layer/` (`make clean && make`) e verificar que `montrics_telemetry.so` (e 32-bit, se aplicável no ambiente) compila sem erros ou warnings novos.

## 5. Verificação de Integração

- [x] 5.1 Executar toda a suíte `pytest` em `service/tests/` após todas as edições e confirmar aprovação de 100% dos testes, atualizando `README.md` caso a nova opção `frame_source` em `config.toml` precise ser documentada.

## Workflow follow-up

- Após implementar e validar todos os itens, arquivar a change com `/openspec-archive-change`.
- Na sequência, iniciar o planejamento e implementação da otimização de memória no ESP32 (frente 2).
