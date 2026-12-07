## ADDED Requirements

### Requirement: Porta serial fixa via configuração
O serviço SHALL exigir que `device_serial_port` esteja informado em `config.toml` e conectar exclusivamente à porta configurada, sem realizar varredura ou auto-descoberta de outras portas seriais do sistema.

#### Scenario: Porta configurada vazia
- **WHEN** `device_serial_port` está vazio na configuração
- **THEN** o serviço registra aviso orientando o preenchimento de `device_serial_port` e não tenta abrir ou sondar outras portas seriais

### Requirement: Validação de limite de tamanho do payload de layout
Antes de transmitir `layout_config` pela serial, o serviço SHALL verificar se o frame serializado cabe no buffer máximo suportado pelo firmware (`49152` bytes de payload).

#### Scenario: Payload de layout excede o limite do firmware
- **WHEN** o frame de `layout_config` gerado ultrapassa `49152` bytes
- **THEN** o serviço registra erro explícito de limite excedido e não transmite um frame truncado ou inválido ao dispositivo

## MODIFIED Requirements

### Requirement: Handshake e fallback de baud rate
O serviço SHALL conectar na taxa configurada (`device_baud_rate`, padrão `460800` bps), enviar `device_search`, tratar erros de decodificação de frame durante mismatch de taxa, tentar fallback automático para `115200` bps quando não houver resposta válida e só prosseguir para envio de `config` e `layout_config` após receber `device_info` válido.

#### Scenario: Dispositivo operando em firmware legado de 115200 bps
- **WHEN** não há resposta válida ou ocorre erro de decodificação na taxa primária diferente de `115200`
- **THEN** o host limpa o buffer de entrada, reconfigura a porta para `115200` bps e reenvia `device_search`

#### Scenario: Handshake sem resposta após fallback
- **WHEN** nem a taxa primária nem `115200` bps retornam um `device_info` válido
- **THEN** o host aborta a inicialização da sessão, fecha a porta serial e tenta novamente no ciclo seguinte sem enviar `layout_config`
