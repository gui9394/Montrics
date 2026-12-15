# frame-capture-layer Specification

## Purpose

Camada nativa de captura de quadros (shim OpenGL e layer Vulkan, em 32 e 64 bits) que intercepta trocas de buffer e presents e emite um datagrama UDP por quadro apresentado para o daemon, sem overlay, sem HUD e sem cálculo de métricas.

## Requirements

### Requirement: Emissão de um datagrama por quadro apresentado

A camada SHALL emitir exatamente um datagrama UDP para `127.0.0.1` na porta configurada (padrão `9881`) a cada troca de buffer GLX/EGL interceptada — incluindo as variantes EGL com damage `eglSwapBuffersWithDamageKHR` e `eglSwapBuffersWithDamageEXT` — e a cada `vkQueuePresentKHR` interceptado, sem agrupar quadros em janelas e sem acumular lotes.

#### Scenario: Quadro apresentado por GLX

- **WHEN** um processo OpenGL chama `glXSwapBuffers` com a camada ativa
- **THEN** a camada envia um datagrama para `127.0.0.1:9881` antes de retornar da troca

#### Scenario: Quadro apresentado por EGL

- **WHEN** um processo OpenGL chama `eglSwapBuffers` com a camada ativa
- **THEN** a camada envia um datagrama para `127.0.0.1:9881` antes de retornar da troca

#### Scenario: Quadro apresentado por EGL com damage KHR

- **WHEN** um processo chama `eglSwapBuffersWithDamageKHR` com a camada ativa
- **THEN** a camada envia exatamente um datagrama para `127.0.0.1:9881` antes de retornar da troca, com o mesmo payload `{pid, seq, t_ns}` das demais trocas

#### Scenario: Quadro apresentado por EGL com damage EXT

- **WHEN** um processo chama `eglSwapBuffersWithDamageEXT` com a camada ativa
- **THEN** a camada envia exatamente um datagrama para `127.0.0.1:9881` antes de retornar da troca, com o mesmo payload `{pid, seq, t_ns}` das demais trocas

#### Scenario: Quadro apresentado por Vulkan

- **WHEN** um processo Vulkan chama `vkQueuePresentKHR` com a camada ativa
- **THEN** a camada envia um datagrama para `127.0.0.1:9881` e repassa o present para a próxima camada da cadeia

#### Scenario: Processo que não apresenta quadros

- **WHEN** um processo carrega a camada mas nunca executa troca de buffer nem present
- **THEN** nenhum datagrama é enviado

### Requirement: Payload de quadro agnóstico de tecnologia

Cada datagrama SHALL conter exatamente as chaves `pid` (inteiro do processo emissor), `seq` (inteiro não negativo que cresce em 1 a cada quadro apresentado no processo) e `t_ns` (inteiro em nanossegundos de um relógio monotônico), e SHALL NOT conter identificador de API nem métricas agregadas.

#### Scenario: Conteúdo de um datagrama

- **WHEN** a camada emite o quadro de número 42 do processo 1234
- **THEN** o datagrama contém `pid` igual a `1234`, `seq` igual a `42` e `t_ns` inteiro não negativo, e nenhuma outra chave

#### Scenario: Sequência crescente por processo

- **WHEN** um processo apresenta três quadros consecutivos
- **THEN** os três datagramas têm o mesmo `pid`, `seq` crescente em 1 e `t_ns` não decrescente

#### Scenario: Payload sem identificador de API

- **WHEN** um quadro é apresentado por Vulkan e outro por OpenGL
- **THEN** os dois datagramas têm o mesmo conjunto de chaves, sem campo que distinga a API usada

### Requirement: Envio best-effort sem bloqueio no caminho de apresentação

A camada SHALL enviar os datagramas sem bloquear o processo hospedeiro: falha de envio SHALL ser descartada sem retry, sem escrita em arquivo no caminho de apresentação e sem alterar o resultado da troca de buffer ou do present.

#### Scenario: Destino UDP indisponível

- **WHEN** não há nenhum processo escutando na porta de destino
- **THEN** a camada descarta o envio, não registra erro no caminho de apresentação e a troca/present retorna o mesmo resultado que retornaria sem a camada

#### Scenario: Socket ainda não inicializado

- **WHEN** o primeiro quadro é apresentado antes de o socket UDP estar pronto
- **THEN** o quadro é apresentado normalmente e nenhum datagrama é enviado naquele quadro

### Requirement: Ativação opt-in por variáveis próprias

A camada SHALL emitir datagramas somente quando a variável de ativação própria estiver definida no processo (`MONTRICS_CAPTURE_ENABLE=1` na layer Vulkan e `MONTRICS_CAPTURE_GL_ENABLE=1` no shim OpenGL) e SHALL permanecer inerte quando a respectiva variável de desativação estiver definida.

#### Scenario: Camada carregada sem opt-in

- **WHEN** um processo carrega a camada sem `MONTRICS_CAPTURE_ENABLE=1` nem `MONTRICS_CAPTURE_GL_ENABLE=1`
- **THEN** nenhum datagrama é enviado e o processo apresenta quadros normalmente

#### Scenario: Opt-in herdado do launcher

- **WHEN** o launcher define `MONTRICS_CAPTURE_ENABLE=1` e inicia o jogo
- **THEN** o processo do jogo herda a variável e a camada emite os datagramas dos presents

#### Scenario: Escape hatch prevalece

- **WHEN** o processo tem a variável de ativação e também a variável de desativação da mesma camada definidas
- **THEN** a camada permanece inerte e nenhum datagrama é enviado

#### Scenario: Coexistência com a camada antiga

- **WHEN** o processo tem apenas `MONTRICS_LAYER_ENABLE=1` (variável da camada antiga) e nenhuma variável da camada nova
- **THEN** a camada nova não é carregada e não emite datagramas

### Requirement: Porta de destino configurável

A camada SHALL enviar para a porta `9881` por padrão e SHALL usar o valor de `MONTRICS_CAPTURE_PORT` quando essa variável contiver um número inteiro válido; valor ausente, vazio ou inválido SHALL manter a porta padrão.

#### Scenario: Porta padrão

- **WHEN** o processo apresenta quadros sem `MONTRICS_CAPTURE_PORT` definida
- **THEN** os datagramas são enviados para `127.0.0.1:9881`

#### Scenario: Porta alternativa

- **WHEN** o processo define `MONTRICS_CAPTURE_PORT=9882`
- **THEN** os datagramas são enviados para `127.0.0.1:9882`

#### Scenario: Porta inválida

- **WHEN** o processo define `MONTRICS_CAPTURE_PORT=abc`
- **THEN** a camada usa a porta padrão `9881`

### Requirement: Cobertura das trocas de buffer e dos resolvedores de símbolo

A camada SHALL interceptar `glXSwapBuffers`, `glXSwapBuffersMscOML`, `eglSwapBuffers`, `eglSwapBuffersWithDamageKHR`, `eglSwapBuffersWithDamageEXT` e os resolvedores `glXGetProcAddress`, `glXGetProcAddressARB` e `eglGetProcAddress`, de modo que aplicações que obtêm a troca por `dlsym` ou por `GetProcAddress` também sejam capturadas.

#### Scenario: Troca resolvida por dlsym

- **WHEN** uma aplicação resolve `glXSwapBuffers` via `dlsym` e a chama a cada quadro
- **THEN** a camada registra um datagrama por troca

#### Scenario: Variante com MSC

- **WHEN** uma aplicação chama `glXSwapBuffersMscOML` a cada quadro
- **THEN** a camada registra exatamente um datagrama por chamada, sem contar duas vezes a troca

#### Scenario: Troca resolvida por GetProcAddress

- **WHEN** uma aplicação resolve `eglSwapBuffers` por `eglGetProcAddress` e a chama a cada quadro
- **THEN** a camada registra um datagrama por troca

#### Scenario: Damage swap resolvido por eglGetProcAddress

- **WHEN** uma aplicação resolve `eglSwapBuffersWithDamageKHR` ou `eglSwapBuffersWithDamageEXT` por `eglGetProcAddress` e a chama a cada quadro
- **THEN** a camada devolve o próprio hook na resolução e registra exatamente um datagrama por chamada, com os retângulos de damage repassados intactos à função real

### Requirement: Camada sem overlay e sem dependência de runtime de HUD

A camada SHALL NOT desenhar overlay, SHALL NOT ler configuração de HUD e SHALL NOT depender de biblioteca de runtime de overlay (ImGui, spdlog, dbus ou wayland); o processo hospedeiro SHALL continuar apresentando quadros sem artefatos visuais.

#### Scenario: Jogo com a camada ativa

- **WHEN** um jogo é iniciado com a camada ativa e apresenta quadros
- **THEN** nenhum elemento é desenhado sobre a imagem do jogo e a apresentação continua idêntica à execução sem a camada

#### Scenario: Bibliotecas de overlay ausentes no host

- **WHEN** o host não possui bibliotecas de overlay, de log estruturado ou de barramento de mensagens instaladas
- **THEN** a camada carrega e emite datagramas normalmente

### Requirement: Manifesto da layer Vulkan com interface negociada

O manifesto da layer Vulkan SHALL declarar `functions` com `vkNegotiateLoaderLayerInterfaceVersion` e SHALL declarar `enable_environment` e `disable_environment` com as variáveis próprias da camada, de modo que o loader só a carregue com opt-in.

#### Scenario: Loader com opt-in

- **WHEN** um processo Vulkan é iniciado com a variável de ativação da camada nova definida
- **THEN** o loader carrega a camada e os presents passam a emitir datagramas

#### Scenario: Loader sem opt-in

- **WHEN** um processo Vulkan é iniciado sem a variável de ativação da camada nova
- **THEN** o loader não carrega a camada e nenhum datagrama é emitido

### Requirement: Disponibilidade em 32 e 64 bits sem colisão com a camada antiga

A instalação SHALL disponibilizar o shim OpenGL, a biblioteca de hooks OpenGL e a layer Vulkan em 64 e em 32 bits, em arquivos e diretórios próprios que não sobrescrevam nem sejam sobrescritos pelos artefatos de `vulkan_layer/`.

#### Scenario: Jogo de 64 bits

- **WHEN** um jogo de 64 bits é iniciado com a camada nova ativa
- **THEN** a variante de 64 bits é carregada e os datagramas são emitidos

#### Scenario: Jogo de 32 bits

- **WHEN** um jogo de 32 bits é iniciado com a camada nova ativa
- **THEN** a variante de 32 bits é carregada e os datagramas são emitidos

#### Scenario: Instalação lado a lado com a camada antiga

- **WHEN** a camada nova e a camada antiga estão instaladas no mesmo host
- **THEN** os dois conjuntos de arquivos coexistem sem sobrescrever um ao outro

### Requirement: Preservação de licenças e marcação de alterações

O código copiado SHALL preservar os avisos de licença originais (MIT do MangoHud e zlib-style do `elfhacks`) e SHALL marcar explicitamente as alterações feitas na redução da camada.

#### Scenario: Arquivo copiado sem alteração de conteúdo

- **WHEN** um arquivo é copiado do MangoHud stable sem mudança de lógica
- **THEN** o aviso de licença original permanece integralmente no arquivo

#### Scenario: Arquivo reduzido

- **WHEN** um arquivo copiado tem trechos removidos ou adaptados
- **THEN** o arquivo mantém o aviso de licença original e inclui uma nota identificando a alteração e a origem

### Requirement: Ativação do shim OpenGL pelo wrapper de lançamento

O wrapper de ativação do shim OpenGL SHALL compor o `LD_PRELOAD` acrescentando o caminho do shim ao final do valor existente, preservando valor e ordem das entradas pré-existentes, e SHALL NOT duplicar o caminho do shim quando já presente. O valor exportado SHALL manter o token literal `$LIB` e o ambiente do comando SHALL conter `MONTRICS_CAPTURE_GL_ENABLE=1`. O wrapper SHALL substituir a si mesmo pelo comando recebido.

#### Scenario: LD_PRELOAD existente preservado com shim ao final

- **WHEN** o wrapper é invocado em um ambiente cujo `LD_PRELOAD` já contém entradas pré-existentes (por exemplo, o overlay do Steam `gameoverlayrenderer.so` em 64 e 32 bits)
- **THEN** o `LD_PRELOAD` do processo resultante contém as entradas originais na mesma ordem, seguidas exatamente uma vez do caminho do shim

#### Scenario: Valor que já contém o shim

- **WHEN** o wrapper é invocado em um ambiente cujo `LD_PRELOAD` já contém o caminho do shim (invocação repetida)
- **THEN** o `LD_PRELOAD` do processo resultante permanece inalterado, com uma única ocorrência do caminho do shim

#### Scenario: LD_PRELOAD ausente ou vazio

- **WHEN** o wrapper é invocado sem `LD_PRELOAD` definido ou com `LD_PRELOAD` vazio
- **THEN** o `LD_PRELOAD` do processo resultante contém apenas o caminho do shim, sem separador `:` inicial ou residual

#### Scenario: Token $LIB preservado literal

- **WHEN** o wrapper compõe o `LD_PRELOAD` a partir de um `HOME` qualquer
- **THEN** o valor exportado contém o token literal `$LIB` no segmento do shim, sem expansão pelo shell do wrapper, de modo que o carregador dinâmico do processo alvo selecione a variante de 32 ou 64 bits

#### Scenario: Opt-in exportado e comando executado no lugar do wrapper

- **WHEN** o wrapper é invocado com um comando como argumentos
- **THEN** o processo resultante executa esse comando com `MONTRICS_CAPTURE_GL_ENABLE=1` no ambiente e o wrapper não permanece como processo pai intermediário

### Requirement: Encaminhamento seguro quando o entry point EGL real não é resolvido

Todo hook EGL SHALL encaminhar a chamada à função real resolvida; quando a função real não for encontrada, o hook SHALL retornar o valor de falha do entry point (`EGL_FALSE` para booleanos, `EGL_NO_DISPLAY`/`NULL` para handles) sem emitir datagrama e sem encerrar o processo hospedeiro.

#### Scenario: Biblioteca EGL ausente no processo

- **WHEN** um processo carrega a camada sem conseguir resolver a biblioteca EGL real e chama um hook EGL
- **THEN** o hook retorna o valor de falha do entry point, não emite datagrama e o processo continua em execução

#### Scenario: Swap com damage sem função real

- **WHEN** a função real `eglSwapBuffersWithDamageKHR` ou `eglSwapBuffersWithDamageEXT` não puder ser resolvida no processo
- **THEN** o hook retorna `EGL_FALSE` sem emitir datagrama e sem alterar os argumentos recebidos
