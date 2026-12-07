## ADDED Requirements

### Requirement: Seleção de provedor de quadros em tempo de inicialização
O monitor de hardware SHALL instanciar `VulkanFrameMonitor` quando `frame_source` for `"vulkan"` e `MangoHudFrameMonitor` quando `frame_source` for `"mangohud"`, recorrendo a `"vulkan"` com aviso no log caso um valor desconhecido seja informado.

#### Scenario: Inicialização com MangoHud configurado
- **WHEN** o monitor de hardware é inicializado com `frame_source = "mangohud"`
- **THEN** a coleta de quadros utiliza `MangoHudFrameMonitor` e encerra sua thread ao chamar `stop()`

### Requirement: Sincronização thread-safe nos monitores de quadros
Os provedores `VulkanFrameMonitor` e `MangoHudFrameMonitor` SHALL proteger atualizações, leituras e expiração por timeout das métricas de quadros com exclusão mútua para evitar estados parciais entre threads.

#### Scenario: Leitura concorrente durante atualização e timeout
- **WHEN** a thread receptora atualiza métricas simultaneamente à chamada de leitura periódica pelo monitor de hardware
- **THEN** o snapshot retornado contém métricas consistentes de um único estado sem mistura entre pacotes ou reset parcial
