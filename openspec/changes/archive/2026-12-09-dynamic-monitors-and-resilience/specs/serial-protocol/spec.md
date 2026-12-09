## MODIFIED Requirements

### Requirement: Porta serial fixa via configuração
O serviço SHALL exigir que `device.serial_port` esteja informado em `~/.config/Montrics/config.yml`, conectar exclusivamente à porta configurada sem varredura automática de outras portas e configurar `write_timeout` ao abrir a porta serial para evitar bloqueios indefinidos de escrita.

#### Scenario: Porta configurada vazia
- **WHEN** `device.serial_port` está vazio em `config.yml`
- **THEN** o serviço registra aviso orientando o preenchimento de `device.serial_port` e não tenta abrir ou sondar outras portas seriais

#### Scenario: Escrita serial com write_timeout configurado
- **WHEN** o `SerialDevice` abre a conexão serial com o ESP32
- **THEN** a porta é configurada tanto com `timeout` de leitura quanto com `write_timeout` finito para interromper escritas travadas e acionar reconexão limpa

### Requirement: Payload canônico em unidades base inteiras no pacote data
Ao construir o pacote `data`, o `SerialDevice` SHALL atuar de forma agnóstica às chaves configuradas, preservando `"type": "data"` no nível raiz e empacotando os sub-objetos aninhados contribuídos por cada monitor com valores canônicos inteiros em `MHz`, `MB`, `°C` e `KB/s`.

#### Scenario: Serialização de telemetria bruta para payload canônico
- **WHEN** o daemon coleta `cpu` (`clock = 4250`, `temp = 62`), `gpu` (`clock = 2350`, `vram_use = 4096`, `temp = 58`) e `net` (`down = 5120`, `up = 1024`)
- **THEN** o pacote `data` contém `"cpu": {"use": ..., "clock": 4250, "temp": 62}`, `"gpu": {"use": ..., "clock": 2350, "temp": 58, "vram_use": 4096, "vram_shared": ...}` e `"net": {"down": 5120, "up": 1024}`

#### Scenario: Serialização de RAM, Swap, VRAM dedicada e VRAM compartilhada
- **WHEN** o daemon serializa memória com `ram_bytes = 8589934592`, `ram_swap_bytes = 536870912`, `vram_bytes = 4294967296` e `vram_shared_bytes = 1073741824`
- **THEN** o pacote `data` contém `"ram": {"use": 8192, "swap": 512}` e `"gpu": {..., "vram_use": 4096, "vram_shared": 1024}`
