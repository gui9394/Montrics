# Design

## Context

Veja `proposal.md` para motivação e escopo. O serviço Python executa duas threads (`HardwareMonitorThread` e `SerialDeviceThread`) além da thread do monitor de frames (`VulkanUdpListenerThread` ou `MangoHudListenerThread`). O firmware ESP32 usa `RX_BUFFER_SIZE = 49152` em `frame_codec.cpp`, e a Vulkan Layer em C roda no thread de apresentação (`vkQueuePresentKHR`) dos jogos.

## Goals / Non-Goals

**Goals:**
- Tornar a conexão serial na porta configurada resiliente a falhas de handshake, baud mismatch e payloads acima do limite do ESP32.
- Permitir alternância entre `VulkanFrameMonitor` e `MangoHudFrameMonitor` por configuração e eliminar condições de corrida entre threads.
- Eliminar I/O síncrono em arquivo no hot-path da Vulkan Layer mantendo diagnóstico opcional via `MONTRICS_LAYER_DEBUG=1`.
- Limpar `fastapi` de `service/pyproject.toml` e `service/poetry.lock`.

**Non-Goals:**
- Não implementar varredura nem auto-descoberta de portas seriais (`device_serial_port` deve ser informada e fixa em `config.toml`).
- Não alterar o formato binário MessagePack nem modificar o firmware ESP32 nesta mudança (otimização de memória do firmware fica para a mudança seguinte).
- Não implementar detecção multi-swapchain completa na Vulkan Layer neste ciclo (apenas remover o gargalo de I/O síncrono no caminho crítico).

## Decisions

1. **Conexão exclusiva na porta serial fixa (`device_serial_port`):**
   - **Escolha:** Manter o comportamento atual onde `_connect_to_device()` abre exclusivamente a porta configurada em `DaemonConfig.device_serial_port`. Quando vazia, apenas registra aviso e aguarda sem sondar outras portas (`/dev/ttyUSB*`, `/dev/ttyACM*`).
   - **Alternativa descartada:** Auto-descoberta com `serial.tools.list_ports`, descartada por decisão do usuário para evitar abertura indevida de outras portas seriais e garantir controle explícito via `config.toml`.

2. **Tratamento de erro em `decode_frame` e handshake obrigatório:**
   - **Escolha:** Envolver `msgpack.unpackb` em `decode_frame()` capturando `msgpack.exceptions.UnpackException` / `ValueError` (retornando `{}` e logando em debug) para que lixo serial durante baud mismatch não derrube o loop antes do fallback para `115200`. Exigir `bool(dev_info)` antes de enviar `config` e `layout_config`; se o handshake falhar mesmo após fallback, fechar a porta e aguardar o próximo ciclo sem enviar layout.
   - **Validação de tamanho:** Verificar `len(packed_payload) <= 49152` (constante `MAX_FIRMWARE_RX_BYTES = 49152`) antes de transmitir `layout_frame`; se exceder, abortar o envio com log de erro claro.

3. **Seleção de `frame_source` e locks nos monitores:**
   - **Escolha:** Campo `frame_source: str = "vulkan"` em `DaemonConfig`. No `HardwareMonitor.__init__`, se `frame_monitor` não for injetado explicitamente, selecionar `MangoHudFrameMonitor()` para `"mangohud"` e `VulkanFrameMonitor()` para `"vulkan"` (com `logger.warning` em valor inválido). Adicionar `self._lock = threading.Lock()` em `VulkanFrameMonitor` e `MangoHudFrameMonitor` protegendo atualização de métricas, `_check_timeout()` e `get_telemetry()`, e chamar `self.frame.stop()` em `HardwareMonitor.stop()`.

4. **Log condicional na Vulkan Layer:**
   - **Escolha:** Checar `getenv("MONTRICS_LAYER_DEBUG")` uma única vez para só escrever em `~/montrics_layer.log` quando `"1"`. Em `my_vkQueuePresentKHR`, não executar `fopen`/`fprintf`/`fclose` por padrão; quando `MONTRICS_LAYER_DEBUG=1`, registrar fora do `g_telemetry_mutex` usando cópia local da string enviada.

5. **Remoção de `fastapi`:**
   - **Escolha:** Remover `"fastapi>=0.110.0"` de `service/pyproject.toml` e atualizar `service/poetry.lock` (ou regenerar ambiente Python funcional para validar os testes).

## Risks / Trade-offs

- **Risco:** `poetry` local está atualmente com erro de biblioteca compartilhada (`libpython3.14.so.1.0`) no host. → **Mitigação:** Validar remoção/testes criando ou atualizando ambiente Python funcional na etapa de implementação e registrar nos `tasks.md`.
