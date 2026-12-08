## MODIFIED Requirements

### Requirement: Payload canônico em unidades base inteiras no pacote data
Ao construir o pacote `data` transmitido ao display, o serviço SHALL emitir exclusivamente unidades base inteiras para frequências (`cpu_clock` e `gpu_clock` em `MHz`), memória (`ram_use` e `vram_use` em `MB`, arredondado a partir de bytes com divisor `1024^2`), temperaturas (`cpu_temp` e `gpu_temp` em `°C`) e rede (`net_down` e `net_up` em `KB/s`, arredondado a partir de bytes/s com divisor `1024`), independentemente de configurações legadas.

#### Scenario: Serialização de telemetria bruta para payload canônico
- **WHEN** o daemon formata o pacote `data` com `cpu_clock = 4250`, `ram_bytes = 8 * 1024**3`, `cpu_temp = 62`, `gpu_clock = 2350`, `vram_bytes = 4 * 1024**3`, `gpu_temp = 58`, `rx_bytes_per_sec = 5242880` e `tx_bytes_per_sec = 1048576`
- **THEN** o payload contém inteiros `"cpu_clock": 4250`, `"ram_use": 8192`, `"cpu_temp": 62`, `"gpu_clock": 2350`, `"vram_use": 4096`, `"gpu_temp": 58`, `"net_down": 5120` e `"net_up": 1024`
