# Spec Delta

## ADDED Requirements

### Requirement: Disponibilidade por monitor na leitura agregada

O `ComponentMonitor` SHALL expor se possui amostra válida no instante da leitura, distinguindo "nunca coletou" e "expirou" de uma amostra real, sem alterar o snapshot zerado publicado. A leitura agregada SHALL informar a disponibilidade de cada monitor configurado, sempre com o conjunto completo de ids.

#### Scenario: Monitor de polling expira por stale_timeout

- **WHEN** o monitor `gpu` não publica amostra válida por mais que `hardware.stale_timeout` e a leitura agregada é consultada
- **THEN** `gpu` é reportado como indisponível e seu payload continua canônico zerado, com as mesmas chaves e tipos de uma amostra real

#### Scenario: Monitor de eventos expira por inatividade

- **WHEN** o monitor `vulkan_frame` fica mais de `2.0` segundos sem pacote UDP
- **THEN** ele é reportado como indisponível, mantém o payload canônico zerado e não emite `WARNING`

#### Scenario: Recuperação de monitor indisponível

- **WHEN** um monitor indisponível volta a publicar amostra válida
- **THEN** a leitura seguinte o reporta como disponível, com `INFO` de recuperação apenas para monitores de polling

#### Scenario: Estado inicial antes da primeira amostra

- **WHEN** a leitura agregada é consultada antes de qualquer amostra de um monitor configurado
- **THEN** esse monitor é reportado como indisponível desde o primeiro instante
