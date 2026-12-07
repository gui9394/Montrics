# vulkan-telemetry-layer Specification

## Purpose

Camada implícita Vulkan em C (32 e 64 bits) que intercepta ciclos de apresentação para medir FPS nativo, FPS de saída, 1% low, frametime e estado de Frame Generation, enviando telemetria via UDP.

## Requirements

### Requirement: Interceptação de quadros nativos e de saída
A camada SHALL interceptar `vkAcquireNextImageKHR` / `vkAcquireNextImage2KHR` para contabilizar quadros da aplicação e `vkQueuePresentKHR` para contabilizar quadros apresentados, calculando métricas em janelas de no mínimo 1 segundo.

#### Scenario: Cálculo de 1% low e detecção de Frame Generation
- **WHEN** a janela acumula 1,0 segundo ou mais e há amostras de `vkAcquireNextImage*` e `vkQueuePresentKHR`
- **THEN** a camada calcula 1% low via ordenação dos maiores frametimes e ativa `fg_active` com histerese de 2 janelas consecutivas quando `fps_out >= fps_app + 8` e `fps_out >= fps_app * 1.35`

### Requirement: Emissão UDP independente de locale
A camada SHALL formatar os campos decimais `ft_app` e `ft_out` com separador ponto (`.`) independentemente do `LC_NUMERIC` do processo e enviá-los via UDP para `127.0.0.1:9881` (ou `MONTRICS_LAYER_PORT`).

#### Scenario: Jogo executando com locale `pt_BR`
- **WHEN** o processo hospedeiro usa separador decimal vírgula no `LC_NUMERIC`
- **THEN** a camada formata `ft_app` e `ft_out` separando parte inteira e centésimos com `.` para manter JSON válido
