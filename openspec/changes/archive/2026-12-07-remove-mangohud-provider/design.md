# Design

## Context

Veja `proposal.md` para motivação e escopo. Atualmente, `DaemonConfig` expõe `frame_source: str = "vulkan"` e `HardwareMonitor` alterna entre `VulkanFrameMonitor` e `MangoHudFrameMonitor`. Como `DaemonConfig.from_dict()` filtra exclusivamente campos declarados em `cls.__dataclass_fields__`, remover `frame_source` não quebra arquivos `config.toml` pré-existentes dos usuários.

## Goals / Non-Goals

**Goals:**
- Remover completamente `MangoHudFrameMonitor` (`service/hardware_monitor/frame/mangohud.py`), `service/tests/test_mangohud.py` e a opção `frame_source`.
- Manter `HardwareMonitor` enxuto instanciando `VulkanFrameMonitor()` por padrão e preservando `self.frame.stop()` em `HardwareMonitor.stop()`.
- Preservar a classe abstrata `FrameMonitor` (`service/hardware_monitor/frame/core.py`) para permitir injeção de mocks em testes unitários.

**Non-Goals:**
- Não alterar `VulkanFrameMonitor` nem a camada C em `vulkan_layer/`.

## Decisions

1. **Remoção completa de `frame_source` em `DaemonConfig`:**
   - **Escolha:** Remover o campo `frame_source` de `DaemonConfig`.
   - **Alternativa considerada:** Manter `frame_source` aceitando apenas `"vulkan"`. Rejeitada por manter configuração sem efeito real.

2. **Preservação de `FrameMonitor` (ABC) e parâmetro `frame_monitor` no `HardwareMonitor`:**
   - **Escolha:** Manter `frame_monitor: Optional[FrameMonitor] = None` no `__init__` de `HardwareMonitor`, fazendo `self.frame = frame_monitor or VulkanFrameMonitor()`.

## Risks / Trade-offs

- **Risco:** Usuários com `frame_source = "mangohud"` no `~/.config/Montrics/config.toml` passarão a usar `VulkanFrameMonitor` automaticamente. → **Mitigação:** `DaemonConfig.from_dict()` ignora chaves desconhecidas sem erro, e `README.md` será atualizado refletindo apenas a Vulkan Layer.
