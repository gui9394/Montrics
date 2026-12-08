# Tasks

## 1. Remoção do Provedor MangoHud e da Opção `frame_source`

- [x] 1.1 Remover `service/hardware_monitor/frame/mangohud.py` e `service/tests/test_mangohud.py`.
- [x] 1.2 Remover `frame_source` de `DaemonConfig` (`service/config/models.py`) e simplificar `HardwareMonitor` (`service/hardware_monitor/hardware_monitor.py`) para usar `frame_monitor or VulkanFrameMonitor()` diretamente (mantendo `self.frame.stop()` em `stop()`), verificando com teste em `service/tests/test_vulkan_layer.py` que `DaemonConfig.from_dict({"frame_source": "mangohud"})` ignora o campo legado sem erro e que `HardwareMonitor` usa `VulkanFrameMonitor` por padrão.

## 2. Atualização de Testes, Documentação e Verificação Final

- [x] 2.1 Atualizar `service/tests/test_vulkan_layer.py` (removendo asserções de `frame_source`) e `README.md` (removendo referência a `frame_source = "vulkan"` ou `"mangohud"`).
- [x] 2.2 Executar toda a suíte `pytest` no DevContainer (`poetry -C service run pytest tests -v`) e confirmar que não restam referências a `mangohud` ou `frame_source` no código/docs via `grep`.

## Workflow follow-up

- Após implementar e validar todos os itens, arquivar a change com `/openspec-archive-change remove-mangohud-provider`.
