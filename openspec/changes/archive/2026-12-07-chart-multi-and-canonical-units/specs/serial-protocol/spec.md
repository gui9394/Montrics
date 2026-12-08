## ADDED Requirements

### Requirement: Payload canônico em unidades base inteiras no pacote data
Ao construir o pacote `data` transmitido ao display, o serviço SHALL emitir exclusivamente unidades base inteiras para frequências (`cpu_clock` e `gpu_clock` em `MHz`), memória (`ram_use` e `vram_use` em `MB`, arredondado a partir de bytes com divisor `1024^2`) e temperaturas (`cpu_temp` e `gpu_temp` em `°C`), independentemente de configurações legadas.

#### Scenario: Serialização de telemetria bruta para payload canônico
- **WHEN** o daemon formata o pacote `data` com `cpu_clock = 4250`, `ram_bytes = 8 * 1024**3`, `cpu_temp = 62`, `gpu_clock = 2350`, `vram_bytes = 4 * 1024**3` e `gpu_temp = 58`
- **THEN** o payload contém inteiros `"cpu_clock": 4250`, `"ram_use": 8192`, `"cpu_temp": 62`, `"gpu_clock": 2350`, `"vram_use": 4096` e `"gpu_temp": 58`
