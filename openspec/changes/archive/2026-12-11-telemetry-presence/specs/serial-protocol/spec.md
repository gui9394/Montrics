# Spec Delta

## ADDED Requirements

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
