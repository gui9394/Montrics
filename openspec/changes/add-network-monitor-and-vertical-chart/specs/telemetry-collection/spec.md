## ADDED Requirements

### Requirement: Coleta de taxa de transferência de rede no Linux
O provedor de rede do `HardwareMonitor` SHALL medir e somar as taxas instantâneas de recepção (download) e transmissão (upload) em bytes por segundo exclusivamente das interfaces especificadas na lista `net_interface`, usando deltas monotônicos via `psutil` e retornando `0` na primeira amostra, após reinício de contador ou quando `net_interface` estiver vazia (registrando aviso no log com as interfaces detectadas).

#### Scenario: Agregação apenas das interfaces configuradas
- **WHEN** `net_interface = ["enp4s0", "wlp5s0"]` e o intervalo de `2,0` segundos registra tráfego em `enp4s0`, `wlp5s0`, `lo` e `docker0`
- **THEN** o snapshot de rede soma apenas `enp4s0` e `wlp5s0` para calcular `rx_bytes_per_sec` e `tx_bytes_per_sec`, ignorando `lo`, `docker0` e demais interfaces fora da lista

#### Scenario: Configuração vazia ou reset de contador
- **WHEN** `net_interface = []` ou o contador de uma interface configurada diminui após reset da interface
- **THEN** o provedor registra `WARNING` listando as interfaces disponíveis (quando `net_interface = []`) e retorna `0` sem interromper o daemon nem produzir valores negativos
