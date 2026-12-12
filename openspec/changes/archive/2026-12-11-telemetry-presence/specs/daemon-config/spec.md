# Spec Delta

## MODIFIED Requirements

### Requirement: Validação de identificadores de monitores

O `ConfigManager` SHALL validar as chaves declaradas em `monitors`, exigindo que cada `id` corresponda ao padrão `[A-Za-z_][A-Za-z0-9_]*` (sem ponto `.`), seja diferente das palavras reservadas `"type"` e `"_status"` e possua um `type` de monitor válido e registrado.

#### Scenario: Identificador inválido ou reservado em monitors

- **WHEN** `config.yml` declara um monitor com chave `"gpu.0"`, `"type"` ou `"_status"`
- **THEN** o carregamento da configuração rejeita a entrada inválida com erro explícito sem iniciar um monitor com chave ambígua ou colidente com o envelope do protocolo

#### Scenario: Colisão com a chave de disponibilidade do pacote data

- **WHEN** `config.yml` declara um monitor com o id `"_status"`
- **THEN** a inicialização falha com `ValueError` citando o id reservado, antes de qualquer thread de coleta iniciar, sem gerar pacote com id ambíguo
