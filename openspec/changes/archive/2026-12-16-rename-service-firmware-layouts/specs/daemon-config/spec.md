# Spec Delta

## ADDED Requirements

### Requirement: Caminho padrão de layout_file sem fallback legado

O `DaemonConfig` e o `SerialDevice` SHALL definir `device-layout/default_320x240/layout.yml` como valor padrão de `device.layout_file` quando o campo estiver ausente ou vazio, e SHALL NOT aplicar fallback automático ou migração para caminhos legados sob `layouts/...`.

#### Scenario: Primeira execução cria configuração com o layout padrão atualizado

- **WHEN** o daemon inicia sem `~/.config/Montrics/config.yml`
- **THEN** o `ConfigManager` grava `device.layout_file` como `"device-layout/default_320x240/layout.yml"`

#### Scenario: Fallback quando layout_file está vazio

- **WHEN** `device.layout_file` está vazio (`""`) na configuração carregada
- **THEN** `SerialDevice` resolve o layout padrão `"device-layout/default_320x240/layout.yml"`

#### Scenario: Configuração existente com caminho legado não sofre fallback

- **WHEN** `~/.config/Montrics/config.yml` define `device.layout_file: "layouts/default_320x240/layout.yml"` e o diretório `layouts/` não existe mais
- **THEN** `SerialDevice` não reescreve nem redireciona automaticamente `"layouts/..."` para `"device-layout/..."`, mantendo falha explícita de arquivo de layout ausente
