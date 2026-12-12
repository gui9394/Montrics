# serial-protocol Specification

## Purpose

Protocolo binário serial entre o daemon Python e o firmware ESP32-2432S028 utilizando enquadramento `[0xAA][0x55][uint16 BE length]` e payloads em MessagePack.

## Requirements

### Requirement: Enquadramento binário e serialização MessagePack
O host e o firmware SHALL trocar mensagens serializadas em MessagePack precedidas pelo cabeçalho de 4 bytes `0xAA 0x55` seguido do tamanho em `uint16` big-endian.

#### Scenario: Decodificação no firmware
- **WHEN** o `FrameCodec` recebe a sequência `0xAA 0x55`, tamanho válido (`<= 49152` bytes) e os bytes do payload
- **THEN** o payload é desserializado com `deserializeMsgPack` e despachado para `PacketDispatcher_ProcessDoc`

### Requirement: Handshake e fallback de baud rate
O serviço SHALL conectar na taxa configurada (`device_baud_rate`, padrão `460800` bps), enviar `device_search`, tratar erros de decodificação de frame durante mismatch de taxa, tentar fallback automático para `115200` bps quando não houver resposta válida e só prosseguir para envio de `config` e `layout_config` após receber `device_info` válido.

#### Scenario: Dispositivo operando em firmware legado de 115200 bps
- **WHEN** não há resposta válida ou ocorre erro de decodificação na taxa primária diferente de `115200`
- **THEN** o host limpa o buffer de entrada, reconfigura a porta para `115200` bps e reenvia `device_search`

#### Scenario: Handshake sem resposta após fallback
- **WHEN** nem a taxa primária nem `115200` bps retornam um `device_info` válido
- **THEN** o host aborta a inicialização da sessão, fecha a porta serial e tenta novamente no ciclo seguinte sem enviar `layout_config`

### Requirement: Porta serial fixa via configuração
O serviço SHALL exigir que `device.serial_port` esteja informado em `~/.config/Montrics/config.yml`, conectar exclusivamente à porta configurada sem varredura automática de outras portas e configurar `write_timeout` ao abrir a porta serial para evitar bloqueios indefinidos de escrita.

#### Scenario: Porta configurada vazia
- **WHEN** `device.serial_port` está vazio em `config.yml`
- **THEN** o serviço registra aviso orientando o preenchimento de `device.serial_port` e não tenta abrir ou sondar outras portas seriais

#### Scenario: Escrita serial com write_timeout configurado
- **WHEN** o `SerialDevice` abre a conexão serial com o ESP32
- **THEN** a porta é configurada tanto com `timeout` de leitura quanto com `write_timeout` finito para interromper escritas travadas e acionar reconexão limpa

### Requirement: Validação de limite de tamanho do payload de layout
Antes de transmitir `layout_config` pela serial, o serviço SHALL verificar se o frame serializado cabe no buffer máximo suportado pelo firmware (`49152` bytes de payload).

#### Scenario: Payload de layout excede o limite do firmware
- **WHEN** o frame de `layout_config` gerado ultrapassa `49152` bytes
- **THEN** o serviço registra erro explícito de limite excedido e não transmite um frame truncado ou inválido ao dispositivo

### Requirement: Configuração dinâmica de rotação e watchdog de inatividade
O firmware SHALL responder a `config` com `screen.rotation` (`landscape`, `landscape_inverted`, `portrait`, `portrait_inverted`) aplicando imediatamente via hardware, persistindo em NVS quando `save` for verdadeiro e realinhando os widgets já carregados na tela sem manter cópia duplicada do documento de layout em RAM; após 2 segundos sem tráfego serial, o firmware SHALL entrar em modo *sleep* preservando a árvore LVGL carregada para retomada imediata ao receber `wake` ou novos pacotes `data`.

#### Scenario: Timeout de inatividade no ESP32
- **WHEN** a tela de splash inicial já terminou e nenhum dado serial chega por mais de `2000` ms
- **THEN** o firmware chama `UI_Sleep()`, desliga o backlight, limpa a GRAM física do display e, ao receber novo pacote `data` ou `wake`, reativa o backlight e atualiza a árvore LVGL existente sem reconstruir o layout a partir de um cache JSON duplicado

#### Scenario: Mudança de rotação com layout já carregado
- **WHEN** o firmware recebe `config` alterando `screen.rotation` enquanto um layout já está ativo na tela
- **THEN** o firmware atualiza a rotação do driver de display, realinha os widgets existentes e invalida a tela sem exigir cópia residente do `JsonDocument` do layout

### Requirement: Sinalização explícita de falha de alocação no `layout_ack`
Quando o carregamento de fontes, ícones ou widgets de `layout_config` falhar por memória insuficiente no ESP32, o firmware SHALL retornar `status: "error"` com `message` descritiva e `free_heap` no pacote `layout_ack`.

#### Scenario: Falha ao alocar buffer de fonte ou ícone durante `layout_config`
- **WHEN** a alocação de memória para uma fonte dinâmica ou ícone retorna erro durante o processamento de `layout_config`
- **THEN** o firmware aborta a carga parcial ou sinaliza `status: "error"` e `message` no `layout_ack` enviado ao host

### Requirement: Payload canônico em unidades base inteiras no pacote data
Ao construir o pacote `data`, o `SerialDevice` SHALL atuar de forma agnóstica às chaves configuradas, preservando `"type": "data"` no nível raiz e empacotando os sub-objetos aninhados contribuídos por cada monitor com valores canônicos inteiros em `MHz`, `MB`, `°C` e `KB/s`.

#### Scenario: Serialização de telemetria bruta para payload canônico
- **WHEN** o daemon coleta `cpu` (`clock = 4250`, `temp = 62`), `gpu` (`clock = 2350`, `vram_use = 4096`, `temp = 58`) e `net` (`down = 5120`, `up = 1024`)
- **THEN** o pacote `data` contém `"cpu": {"use": ..., "clock": 4250, "temp": 62}`, `"gpu": {"use": ..., "clock": 2350, "temp": 58, "vram_use": 4096, "vram_shared": ...}` e `"net": {"down": 5120, "up": 1024}`

#### Scenario: Serialização de RAM, Swap, VRAM dedicada e VRAM compartilhada
- **WHEN** o daemon serializa memória com `ram_bytes = 8589934592`, `ram_swap_bytes = 536870912`, `vram_bytes = 4294967296` e `vram_shared_bytes = 1073741824`
- **THEN** o pacote `data` contém `"ram": {"use": 8192, "swap": 512}` e `"gpu": {..., "vram_use": 4096, "vram_shared": 1024}`

### Requirement: Chave reservada `_status` no pacote data

O pacote `data` SHALL conter a chave reservada `_status` no nível raiz, mapeando cada id de monitor configurado para um booleano (`true` quando há amostra válida publicada, `false` quando indisponível), sempre com o conjunto completo de ids.

#### Scenario: Monitores mistos no mesmo pacote

- **WHEN** `cpu` e `gpu` publicam amostras válidas e `net` expirou por `stale_timeout`
- **THEN** o pacote `data` contém `_status: {"cpu": true, "gpu": true, "net": false}` junto aos payloads canônicos de cada monitor

#### Scenario: Antes da primeira amostra

- **WHEN** o daemon envia o primeiro pacote `data` antes de qualquer amostra válida
- **THEN** `_status` traz `false` para todos os monitores configurados, com os respectivos payloads canônicos zerados

#### Scenario: Conjunto de ids sempre completo

- **WHEN** parte dos monitores responde e outra parte está indisponível
- **THEN** `_status` lista todos os ids configurados, sem omitir os indisponíveis
