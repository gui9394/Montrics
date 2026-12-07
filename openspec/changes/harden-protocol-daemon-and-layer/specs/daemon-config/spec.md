## ADDED Requirements

### Requirement: Seleção configurável da fonte de telemetria de quadros
O sistema SHALL suportar a configuração `frame_source` em `config.toml` aceitando os valores `"vulkan"` (padrão) e `"mangohud"`.

#### Scenario: Uso de valor padrão quando `frame_source` está ausente
- **WHEN** `config.toml` não define `frame_source`
- **THEN** o daemon assume `frame_source = "vulkan"`

#### Scenario: Seleção explícita de MangoHud
- **WHEN** `config.toml` define `frame_source = "mangohud"`
- **THEN** o daemon carrega a configuração preservando `"mangohud"` como fonte ativa de quadros

## REMOVED Requirements

### Requirement: Dependência web FastAPI no pacote do serviço
**Reason**: Não há nem haverá API HTTP ou interface web no serviço (`service/`).
**Migration**: Remover `fastapi` das dependências em `service/pyproject.toml` e atualizar `service/poetry.lock`.
