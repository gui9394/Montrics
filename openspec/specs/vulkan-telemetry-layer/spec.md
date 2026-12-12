# vulkan-telemetry-layer Specification

## Purpose

Camada implícita Vulkan em C (32 e 64 bits) que intercepta ciclos de apresentação para medir FPS nativo, FPS de saída, 1% low, frametime e estado de Frame Generation, enviando telemetria via UDP.

## Requirements

### Requirement: Interceptação de quadros nativos e de saída
A camada SHALL interceptar `vkAcquireNextImageKHR` / `vkAcquireNextImage2KHR` e `vkQueuePresentKHR`, calculando métricas em janelas de no mínimo 1 segundo e mantendo `fps_app_min` e `fps_out_min` inicializados e emitidos como inteiros `>= 0` (sem sentinela `-1`), usando sinalização explícita para fallback a `fps_out_min`.

#### Scenario: Cálculo de 1% low e detecção de Frame Generation
- **WHEN** a janela acumula 1,0 segundo ou mais e há amostras de `vkAcquireNextImage*` e `vkQueuePresentKHR`
- **THEN** a camada calcula 1% low via ordenação dos maiores frametimes e ativa `fg_active` com histerese de 2 janelas consecutivas quando `fps_out >= fps_app + 8` e `fps_out >= fps_app * 1.35`

#### Scenario: Emissão de fps_*_min não negativos sem sentinela -1
- **WHEN** a camada envia telemetria UDP antes de `fps_app_min` próprio ser calculado (ex.: Frame Generation inativo ou janela inicial sem amostras de aplicação)
- **THEN** `fps_app_min` e `fps_out_min` emitidos no JSON UDP são inteiros `>= 0` (com `fps_app_min` herdando `fps_out_min` quando aplicável), nunca `-1`

### Requirement: Emissão UDP independente de locale
A camada SHALL formatar os campos decimais `ft_app` e `ft_out` com separador ponto (`.`) independentemente do `LC_NUMERIC` do processo e enviá-los via UDP para `127.0.0.1:9881` (ou `MONTRICS_LAYER_PORT`).

#### Scenario: Jogo executando com locale `pt_BR`
- **WHEN** o processo hospedeiro usa separador decimal vírgula no `LC_NUMERIC`
- **THEN** a camada formata `ft_app` e `ft_out` separando parte inteira e centésimos com `.` para manter JSON válido

### Requirement: Caminho crítico de apresentação sem I/O síncrono de arquivo por padrão
A camada Vulkan SHALL evitar operações síncronas de abertura, escrita e fechamento de arquivo em `~/montrics_layer.log` durante `vkQueuePresentKHR` em operação normal, permitindo diagnóstico em arquivo apenas quando `MONTRICS_LAYER_DEBUG=1` estiver definido.

#### Scenario: Execução normal sem variável de debug
- **WHEN** um aplicativo Vulkan executa com a camada ativa e `MONTRICS_LAYER_DEBUG` não está definido como `1`
- **THEN** a camada envia os pacotes UDP normalmente sem abrir ou gravar em `~/montrics_layer.log` a cada janela de telemetria

#### Scenario: Diagnóstico habilitado explicitamente
- **WHEN** `MONTRICS_LAYER_DEBUG=1` está definido no ambiente do aplicativo
- **THEN** a camada registra mensagens de diagnóstico em arquivo fora da seção crítica de medição de frames ou de forma controlada pelo debug explícito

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
