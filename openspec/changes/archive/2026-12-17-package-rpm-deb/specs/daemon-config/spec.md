# Spec Delta

## ADDED Requirements

### Requirement: Resolução de layout_file com til e diretório de configuração do usuário

Ao resolver `device.layout_file`, o `SerialDevice` SHALL expandir `~` para o diretório do usuário e, para caminhos relativos, procurar também em `~/.config/Montrics/` além do diretório de trabalho atual e da raiz do repositório; se não encontrar o arquivo, SHALL registrar erro claro orientando onde obter o `layout.yml` e como configurar `device.layout_file`.

#### Scenario: Caminho com til expandido para o diretório do usuário
- **WHEN** `device.layout_file` está configurado como `"~/layouts/custom/layout.yml"` e o arquivo existe sob `$HOME/layouts/custom/layout.yml`
- **THEN** `SerialDevice.get_layout_payload()` expande `~` e carrega o layout desse caminho

#### Scenario: Caminho relativo resolvido em ~/.config/Montrics/
- **WHEN** `device.layout_file` é um caminho relativo (como `"default_320x240/layout.yml"` ou `"device-layout/default_320x240/layout.yml"`) inexistente no CWD e o arquivo existe sob `~/.config/Montrics/`
- **THEN** `SerialDevice.get_layout_payload()` resolve e carrega o arquivo a partir de `~/.config/Montrics/`

#### Scenario: Layout ausente gera orientação clara no log
- **WHEN** nenhum dos caminhos candidatos contém o `layout.yml` configurado (inclusive quando o pacote instalado não embute `device-layout/`)
- **THEN** `SerialDevice.get_layout_payload()` registra mensagem de erro orientando o usuário a baixar/copiar o layout desejado para `~/.config/Montrics/` (ou outra pasta) e configurar `device.layout_file` em `~/.config/Montrics/config.yml`, retornando layout vazio sem encerrar o daemon
