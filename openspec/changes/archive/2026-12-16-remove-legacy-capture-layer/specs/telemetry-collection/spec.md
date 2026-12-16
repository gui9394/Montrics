# Spec Delta

## ADDED Requirements

### Requirement: Rejeição do provedor legado vulkan_frame

O `ComponentRegistry` SHALL NOT registrar o tipo `vulkan_frame` e SHALL rejeitar qualquer tentativa de construção desse tipo com `ValueError`, mantendo `frame_udp` como único tipo de monitor de quadros suportado.

#### Scenario: Tentativa de construir monitor vulkan_frame no registro

- **WHEN** `ComponentRegistry.create_component()` é chamado com `type: "vulkan_frame"`
- **THEN** o método lança `ValueError` indicando tipo de monitor não suportado, sem fallback para `FrameUdpProvider`

## MODIFIED Requirements

### Requirement: Estabilidade do schema de payload entre amostra e estado zerado

Para cada tipo de monitor, o payload publicado SHALL conter exatamente as mesmas chaves e os mesmos tipos tanto quando há amostra válida quanto quando o estado é zerado, seja antes da primeira amostra ou após expiração, sem chaves ausentes, extras ou com tipo diferente.

#### Scenario: Estado zerado e amostra válida publicam o mesmo schema

- **WHEN** um monitor de GPU é consultado antes da primeira amostra e, em seguida, após receber uma amostra válida
- **THEN** ambas as leituras contêm `use`, `clock`, `temp`, `vram_use` e `vram_shared`, com inteiros zero no estado zerado e os valores coletados na amostra

#### Scenario: Tipo booleano preservado no estado zerado

- **WHEN** o monitor `frame_udp` expira por inatividade antes de qualquer pacote UDP
- **THEN** o payload contém `fg_active` como `False` booleano, e não como inteiro `0`, mantendo o tipo do schema canônico

### Requirement: Disponibilidade por monitor na leitura agregada

O `ComponentMonitor` SHALL expor se possui amostra válida no instante da leitura, distinguindo "nunca coletou" e "expirou" de uma amostra real, sem alterar o snapshot zerado publicado. A leitura agregada SHALL informar a disponibilidade de cada monitor configurado, sempre com o conjunto completo de ids.

#### Scenario: Monitor de polling expira por stale_timeout

- **WHEN** o monitor `gpu` não publica amostra válida por mais que `hardware.stale_timeout` e a leitura agregada é consultada
- **THEN** `gpu` é reportado como indisponível e seu payload continua canônico zerado, com as mesmas chaves e tipos de uma amostra real

#### Scenario: Monitor de eventos expira por inatividade

- **WHEN** o monitor `frame_udp` fica mais de `2.0` segundos sem pacote UDP
- **THEN** ele é reportado como indisponível, mantém o payload canônico zerado e não emite `WARNING`

#### Scenario: Recuperação de monitor indisponível

- **WHEN** um monitor indisponível volta a publicar amostra válida
- **THEN** a leitura seguinte o reporta como disponível, com `INFO` de recuperação apenas para monitores de polling

#### Scenario: Estado inicial antes da primeira amostra

- **WHEN** a leitura agregada é consultada antes de qualquer amostra de um monitor configurado
- **THEN** esse monitor é reportado como indisponível desde o primeiro instante

## REMOVED Requirements

### Requirement: Recepção de telemetria de quadros via UDP
**Reason**: O provedor legado `VulkanFrameProvider` (`vulkan_frame`) e a variável `MONTRICS_LAYER_PORT` foram removidos em favor de `FrameUdpProvider` (`frame_udp`).
**Migration**: Remover `service/hardware_monitor/frame/vulkan_layer.py`, seu export em `service/hardware_monitor/__init__.py` e `_build_vulkan_frame` em `service/hardware_monitor/hardware_monitor.py`; utilizar `frame_udp` com parâmetro `port` no monitor.
