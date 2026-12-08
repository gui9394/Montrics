## MODIFIED Requirements

### Requirement: Payload canônico em unidades base inteiras no pacote data
Ao construir o pacote `data` transmitido ao display, o serviço SHALL emitir exclusivamente unidades base inteiras para frequências (`cpu_clock` e `gpu_clock` em `MHz`), memória (`ram_use`, `ram_swap`, `vram_use` para VRAM dedicada e `vram_shared` para memória GTT compartilhada, em `MB` arredondados a partir de bytes com divisor `1024^2`) e temperaturas (`cpu_temp` e `gpu_temp` em `°C`).

#### Scenario: Serialização de telemetria bruta para payload canônico
- **WHEN** o daemon formata o pacote `data` com `cpu_clock = 4250`, `ram_bytes = 8 * 1024**3`, `cpu_temp = 62`, `gpu_clock = 2350`, `vram_bytes = 4 * 1024**3` e `gpu_temp = 58`
- **THEN** o payload contém inteiros `"cpu_clock": 4250`, `"ram_use": 8192`, `"cpu_temp": 62`, `"gpu_clock": 2350`, `"vram_use": 4096` e `"gpu_temp": 58`

#### Scenario: Serialização de RAM, Swap, VRAM dedicada e VRAM compartilhada
- **WHEN** o daemon serializa telemetria com `ram_bytes = 8589934592`, `ram_swap_bytes = 536870912`, `vram_bytes = 4294967296` e `vram_shared_bytes = 1073741824`
- **THEN** o pacote `data` contém `"ram_use": 8192`, `"ram_swap": 512`, `"vram_use": 4096` e `"vram_shared": 1024`
