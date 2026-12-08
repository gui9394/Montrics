# vulkan-telemetry-layer Specification

## Purpose

Camada implícita Vulkan em C (32 e 64 bits) que intercepta ciclos de apresentação para medir FPS nativo, FPS de saída, 1% low, frametime e estado de Frame Generation, enviando telemetria via UDP.

## Requirements

### Requirement: Interceptação de quadros nativos e de saída
A camada SHALL interceptar `vkAcquireNextImageKHR` / `vkAcquireNextImage2KHR` e `vkQueuePresentKHR`, calculando métricas em janelas de no mínimo 1 segundo e mantendo `fps_app_min` e `fps_out_min` inicializados e emitidos como inteiros `>= 0` (sem sentinela `-1`), usando sinalização explícita para fallback a `fps_out_min`.

#### Scenario: Cálculo de 1% low e detecção de Frame Generation
- **WHEN** a janela acumula 1,0 segundo ou mais e há amostras de `vkAcquireNextImage*` e `vkQueuePresentKHR`
- **THEN** a camada calcula 1% low via ordenação dos maiores frametimes e ativa `fg_active` com histerese de 2 janelas consecutivas quando `fps_out >= fps_app + 8` e `fps_out >= fps_app * 1.35`

#### Scenario: Emissão de fps_*_min não negativos sem sentinela -1
- **WHEN** a camada envia telemetria UDP antes de `fps_app_min` próprio ser calculado (ex.: Frame Generation inativo ou janela inicial sem amostras de aplicação)
- **THEN** `fps_app_min` e `fps_out_min` emitidos no JSON UDP são inteiros `>= 0` (com `fps_app_min` herdando `fps_out_min` quando aplicável), nunca `-1`

### Requirement: Emissão UDP independente de locale
A camada SHALL formatar os campos decimais `ft_app` e `ft_out` com separador ponto (`.`) independentemente do `LC_NUMERIC` do processo e enviá-los via UDP para `127.0.0.1:9881` (ou `MONTRICS_LAYER_PORT`).

#### Scenario: Jogo executando com locale `pt_BR`
- **WHEN** o processo hospedeiro usa separador decimal vírgula no `LC_NUMERIC`
- **THEN** a camada formata `ft_app` e `ft_out` separando parte inteira e centésimos com `.` para manter JSON válido

### Requirement: Caminho crítico de apresentação sem I/O síncrono de arquivo por padrão
A camada Vulkan SHALL evitar operações síncronas de abertura, escrita e fechamento de arquivo em `~/montrics_layer.log` durante `vkQueuePresentKHR` em operação normal, permitindo diagnóstico em arquivo apenas quando `MONTRICS_LAYER_DEBUG=1` estiver definido.

#### Scenario: Execução normal sem variável de debug
- **WHEN** um aplicativo Vulkan executa com a camada ativa e `MONTRICS_LAYER_DEBUG` não está definido como `1`
- **THEN** a camada envia os pacotes UDP normalmente sem abrir ou gravar em `~/montrics_layer.log` a cada janela de telemetria

#### Scenario: Diagnóstico habilitado explicitamente
- **WHEN** `MONTRICS_LAYER_DEBUG=1` está definido no ambiente do aplicativo
- **THEN** a camada registra mensagens de diagnóstico em arquivo fora da seção crítica de medição de frames ou de forma controlada pelo debug explícito
