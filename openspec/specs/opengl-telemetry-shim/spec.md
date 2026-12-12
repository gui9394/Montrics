# opengl-telemetry-shim Specification

## Purpose

Captação de telemetria de quadros (FPS, 1% low e frametime de saída) de processos OpenGL via pré-carregamento de biblioteca, publicando o payload canônico do monitor de frames por UDP.

## Requirements

### Requirement: Captura de quadros em processos OpenGL
O shim SHALL medir os quadros apresentados por processos OpenGL cujas trocas de buffer passam por GLX ou EGL, incluindo as variantes que informam a região danificada, e SHALL medir também aplicações SDL/FNA3D por meio da troca pública `SDL_GL_SwapWindow`.

#### Scenario: Troca GLX por símbolo direto
- **WHEN** um jogo OpenGL chama a troca de buffers GLX exportada pela biblioteca do sistema a cada quadro
- **THEN** o shim registra um quadro por troca e alimenta a janela de medição corrente

#### Scenario: Troca via SDL/FNA3D
- **WHEN** uma aplicação SDL/FNA3D chama `SDL_GL_SwapWindow` a cada quadro
- **THEN** o shim registra um quadro, sem contar duas vezes a troca GLX/EGL interna

#### Scenario: Variante com região danificada
- **WHEN** o jogo usa a variante de troca de buffers que informa a região danificada
- **THEN** o shim registra o quadro normalmente, sem tratar a chamada como troca desconhecida

### Requirement: Captura SDL sem interpor dlsym
O shim SHALL capturar aplicações SDL/FNA3D pelo hook de `SDL_GL_SwapWindow` e SHALL NOT exportar ou interpor `dlsym`, para não interferir na cadeia do Steam runtime.

#### Scenario: Jogo SDL inicia com o shim
- **WHEN** um jogo SDL/FNA3D é iniciado com o shim pré-carregado
- **THEN** o jogo inicia normalmente e os quadros são medidos pelo hook de `SDL_GL_SwapWindow`, sem pacotes duplicados da troca GLX/EGL interna

### Requirement: Emissão do payload canônico do monitor de frames
O shim SHALL emitir, ao fechar cada janela de no mínimo 1 segundo de apresentação, um pacote JSON via UDP para `127.0.0.1:9881` (ou `MONTRICS_LAYER_PORT`) com as chaves `fps_app`, `fps_app_min`, `ft_app`, `fps_out`, `fps_out_min`, `ft_out` e `fg_active`.

#### Scenario: Janela com quadros apresentados
- **WHEN** a janela acumula 1,0 segundo ou mais de trocas de buffer
- **THEN** o shim envia um único pacote UDP com as sete chaves canônicas e valores de FPS e 1% low inteiros não negativos

#### Scenario: Ausência de sinal de Frame Generation
- **WHEN** o shim publica um pacote
- **THEN** `fps_app` e `fps_app_min` são iguais a `fps_out` e `fps_out_min`, e `fg_active` é `false`

#### Scenario: Processo sem apresentação
- **WHEN** o processo carrega o shim mas não executa troca de buffers
- **THEN** nenhum pacote é emitido

### Requirement: Formatação decimal independente de locale
O shim SHALL formatar `ft_app` e `ft_out` com separador ponto, independentemente do `LC_NUMERIC` do processo hospedeiro, para manter o JSON válido.

#### Scenario: Jogo executando com locale pt_BR
- **WHEN** o processo hospedeiro usa separador decimal vírgula no `LC_NUMERIC`
- **THEN** o shim formata `ft_app` e `ft_out` separando a parte inteira dos centésimos com ponto

### Requirement: 1% low e descarte de descontinuidade
O shim SHALL calcular `fps_out_min` pela média dos maiores frametimes da janela (1% das amostras, no mínimo uma) e SHALL descartar a janela corrente, sem emitir pacote, quando o intervalo entre duas trocas exceder 250 ms.

#### Scenario: Janela com amostras de frametime
- **WHEN** a janela fecha com amostras de intervalo entre trocas
- **THEN** `fps_out_min` corresponde à média dos maiores frametimes da janela e `ft_out` ao último intervalo medido

#### Scenario: Descontinuidade por ociosidade
- **WHEN** o intervalo entre duas trocas consecutivas excede 250 ms (alt-tab, pause)
- **THEN** o shim reinicia a janela sem emitir pacote e sem incluir o intervalo ocioso nas amostras de frametime

### Requirement: Ativação opt-in por processo
O shim SHALL emitir telemetria somente quando `MONTRICS_GL_ENABLE=1` estiver definido no ambiente do processo e SHALL permanecer inerte quando a biblioteca for pré-carregada sem essa variável.

#### Scenario: Wrapper ativa a telemetria
- **WHEN** o jogo é iniciado pelo wrapper de ativação, que define `MONTRICS_GL_ENABLE=1` e pré-carrega o shim
- **THEN** o shim mede as trocas de buffer e emite os pacotes da janela

#### Scenario: Pré-carregamento sem opt-in
- **WHEN** o shim é pré-carregado em um processo sem `MONTRICS_GL_ENABLE=1`
- **THEN** o shim não mede quadros e não emite nenhum pacote

### Requirement: Caminho de apresentação sem I/O síncrono de arquivo
O shim SHALL evitar abrir, escrever e fechar arquivo de log durante a troca de buffers em operação normal, permitindo diagnóstico em arquivo apenas quando `MONTRICS_GL_DEBUG=1` estiver definido.

#### Scenario: Execução normal sem variável de debug
- **WHEN** um jogo OpenGL executa com o shim ativo e `MONTRICS_GL_DEBUG` não está definido como `1`
- **THEN** o shim envia os pacotes UDP sem abrir nem gravar arquivo de log a cada janela

#### Scenario: Diagnóstico habilitado explicitamente
- **WHEN** `MONTRICS_GL_DEBUG=1` está definido no ambiente do jogo
- **THEN** o shim registra mensagens de diagnóstico em `~/montrics_gl.log`

### Requirement: Disponibilidade em 32 e 64 bits e no sandbox do Steam
A instalação SHALL disponibilizar o shim para processos de 64 e de 32 bits e SHALL instalar a biblioteca e o wrapper de ativação tanto no diretório do usuário do host quanto no diretório do app Steam Flatpak, de modo que o caminho usado na launch option exista dentro do sandbox.

#### Scenario: Jogo de 32 bits
- **WHEN** um jogo OpenGL de 32 bits é iniciado pelo wrapper de ativação
- **THEN** o carregador dinâmico carrega a variante de 32 bits do shim e a telemetria é emitida

#### Scenario: Jogo no Steam Flatpak
- **WHEN** um jogo é iniciado dentro do sandbox do Steam Flatpak pelo wrapper instalado
- **THEN** o wrapper e o shim são encontrados no caminho do usuário dentro do sandbox e a telemetria é emitida
