# Spec Delta

## ADDED Requirements

### Requirement: Ativação opt-in da camada implícita
Os manifestos da camada SHALL exigir `MONTRICS_LAYER_ENABLE=1` via `enable_environment` para que o loader carregue a biblioteca e SHALL usar `disable_environment` com `MONTRICS_LAYER_DISABLE` como escape hatch. Quando as duas variáveis estiverem definidas no processo, a camada SHALL permanecer desabilitada.

#### Scenario: Aplicativo Vulkan fora do escopo opt-in
- **WHEN** um aplicativo Vulkan é iniciado sem `MONTRICS_LAYER_ENABLE=1` no ambiente
- **THEN** o loader não carrega a camada, nenhum pacote UDP é emitido e o aplicativo não sofre overhead de medição

#### Scenario: Jogo herda o opt-in do launcher
- **WHEN** o Steam é iniciado com `MONTRICS_LAYER_ENABLE=1` e lança um jogo
- **THEN** o processo do jogo herda a variável, a camada é carregada e a telemetria é emitida a partir dos presents, sem configuração por jogo

#### Scenario: Escape hatch por jogo prevalece
- **WHEN** o processo do jogo recebe `MONTRICS_LAYER_ENABLE=1` e `MONTRICS_LAYER_DISABLE=1`
- **THEN** a camada permanece desabilitada e nenhum pacote UDP é emitido

### Requirement: Instalação dos manifestos opt-in nas duas cópias
`vulkan_layer/install.sh` SHALL instalar os manifestos opt-in de 64 e 32 bits, com as respectivas bibliotecas, em `~/.local/share/vulkan/implicit_layer.d/` e, quando a instalação Flatpak do Steam existir, também em `~/.var/app/com.valvesoftware.Steam/.local/share/vulkan/implicit_layer.d/`.

#### Scenario: Host com Steam Flatpak
- **WHEN** o script de instalação roda em um host com o Steam Flatpak instalado
- **THEN** as duas cópias contêm os manifestos com `enable_environment` e as bibliotecas de 64 e 32 bits correspondentes

#### Scenario: Host sem Steam Flatpak
- **WHEN** o script de instalação roda em um host sem `~/.var/app/com.valvesoftware.Steam`
- **THEN** apenas a cópia de `~/.local/share/vulkan/implicit_layer.d/` é instalada, sem falhar

### Requirement: Descarte de janela aberta por descontinuidade de apresentação
A camada SHALL descartar a janela corrente e reiniciar a medição quando o intervalo entre presents consecutivos exceder 250 ms, sem emitir pacote com `fps_out` derivado do tempo ocioso. Amostras de frametime de intervalos acima do limiar SHALL NOT ser incluídas no cálculo de 1% low.

#### Scenario: Alt-tab ou pause retoma apresentação
- **WHEN** um jogo fica 5 segundos sem presents e volta a apresentar
- **THEN** a primeira janela após a retomada inicia do zero e não emite pacote com `fps_out = 0` nem frametime derivado dos 5 segundos ociosos

#### Scenario: Apresentador esporádico
- **WHEN** um processo apresenta um frame a cada ~2 segundos
- **THEN** nenhuma janela atinge 1,0 segundo sem descontinuidade e nenhum pacote é emitido

#### Scenario: Jogo em taxa baixa porém contínua
- **WHEN** um jogo apresenta a 5 fps (200 ms por frame)
- **THEN** a janela não é descartada e o pacote reflete a taxa efetivamente medida

#### Scenario: Hitch acima do limiar
- **WHEN** um hitch de 400 ms ocorre durante uma sessão contínua
- **THEN** a janela é reiniciada e o frametime do hitch não entra no cálculo de 1% low
