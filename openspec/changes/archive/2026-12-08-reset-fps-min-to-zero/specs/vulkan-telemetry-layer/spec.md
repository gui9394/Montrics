## MODIFIED Requirements

### Requirement: Interceptação de quadros nativos e de saída
A camada SHALL interceptar `vkAcquireNextImageKHR` / `vkAcquireNextImage2KHR` e `vkQueuePresentKHR`, calculando métricas em janelas de no mínimo 1 segundo e mantendo `fps_app_min` e `fps_out_min` inicializados e emitidos como inteiros `>= 0` (sem sentinela `-1`), usando sinalização explícita para fallback a `fps_out_min`.

#### Scenario: Cálculo de 1% low e detecção de Frame Generation
- **WHEN** a janela acumula 1,0 segundo ou mais e há amostras de `vkAcquireNextImage*` e `vkQueuePresentKHR`
- **THEN** a camada calcula 1% low via ordenação dos maiores frametimes e ativa `fg_active` com histerese de 2 janelas consecutivas quando `fps_out >= fps_app + 8` e `fps_out >= fps_app * 1.35`

#### Scenario: Emissão de fps_*_min não negativos sem sentinela -1
- **WHEN** a camada envia telemetria UDP antes de `fps_app_min` próprio ser calculado (ex.: Frame Generation inativo ou janela inicial sem amostras de aplicação)
- **THEN** `fps_app_min` e `fps_out_min` emitidos no JSON UDP são inteiros `>= 0` (com `fps_app_min` herdando `fps_out_min` quando aplicável), nunca `-1`
