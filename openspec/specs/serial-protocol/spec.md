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
O `SerialDevice` SHALL conectar na taxa configurada (`device_baud_rate`, padrão `460800` bps), enviar `device_search` e tentar fallback automático para `115200` bps se não houver resposta.

#### Scenario: Dispositivo operando em firmware legado de 115200 bps
- **WHEN** não há resposta ao `device_search` na taxa primária diferente de `115200`
- **THEN** o host reconfigura a porta para `115200` bps e reenvia `device_search`

### Requirement: Configuração dinâmica de rotação e watchdog de inatividade
O firmware SHALL responder a `config` com `screen.rotation` (`landscape`, `landscape_inverted`, `portrait`, `portrait_inverted`) aplicando imediatamente via hardware e persistindo em NVS quando `save` for verdadeiro, entrando em modo *sleep* após 2 segundos sem tráfego serial.

#### Scenario: Timeout de inatividade no ESP32
- **WHEN** a tela de splash inicial já terminou e nenhum dado serial chega por mais de `2000` ms
- **THEN** o firmware chama `UI_Sleep()`, desliga o backlight e limpa a GRAM do display
