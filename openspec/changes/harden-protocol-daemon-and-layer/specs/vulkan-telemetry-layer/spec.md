## ADDED Requirements

### Requirement: Caminho crítico de apresentação sem I/O síncrono de arquivo por padrão
A camada Vulkan SHALL evitar operações síncronas de abertura, escrita e fechamento de arquivo em `~/montrics_layer.log` durante `vkQueuePresentKHR` em operação normal, permitindo diagnóstico em arquivo apenas quando `MONTRICS_LAYER_DEBUG=1` estiver definido.

#### Scenario: Execução normal sem variável de debug
- **WHEN** um aplicativo Vulkan executa com a camada ativa e `MONTRICS_LAYER_DEBUG` não está definido como `1`
- **THEN** a camada envia os pacotes UDP normalmente sem abrir ou gravar em `~/montrics_layer.log` a cada janela de telemetria

#### Scenario: Diagnóstico habilitado explicitamente
- **WHEN** `MONTRICS_LAYER_DEBUG=1` está definido no ambiente do aplicativo
- **THEN** a camada registra mensagens de diagnóstico em arquivo fora da seção crítica de medição de frames ou de forma controlada pelo debug explícito
