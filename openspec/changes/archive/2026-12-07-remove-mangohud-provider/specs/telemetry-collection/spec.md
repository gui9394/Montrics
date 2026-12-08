## MODIFIED Requirements

### Requirement: Sincronização thread-safe nos monitores de quadros
O provedor `VulkanFrameMonitor` SHALL proteger atualizações, leituras e expiração por timeout das métricas de quadros com exclusão mútua para evitar estados parciais entre threads.

#### Scenario: Leitura concorrente durante atualização e timeout
- **WHEN** a thread receptora atualiza métricas simultaneamente à chamada de leitura periódica pelo monitor de hardware
- **THEN** o snapshot retornado contém métricas consistentes de um único estado sem mistura entre pacotes ou reset parcial

## REMOVED Requirements

### Requirement: Seleção de provedor de quadros em tempo de inicialização
**Reason**: Com a remoção de `MangoHudFrameMonitor`, o `HardwareMonitor` utiliza sempre `VulkanFrameMonitor` por padrão (ou um `FrameMonitor` injetado via construtor em testes).
**Migration**: Remover `_create_frame_monitor()` e referências a `MangoHudFrameMonitor` em `HardwareMonitor`.
