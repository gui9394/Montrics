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

### Requirement: Artefatos de build fora da raiz do código-fonte

O build nativo da camada SHALL gravar objetos, bibliotecas e executáveis de harness em um diretório de build próprio (`build/` por padrão, sobrescrevível por `BUILD_DIR`), SHALL NOT deixar nenhum artefato gerado (`.o`, `.so` ou binário de harness) na raiz de `daemon-frame-capture/` e SHALL remover o diretório de build inteiro em `clean`.

#### Scenario: Build padrão

- **WHEN** o build nativo é executado sem `BUILD_DIR` definido
- **THEN** todos os artefatos ficam em `daemon-frame-capture/build/` e não há `.o`, `.so` nem binário de harness na raiz de `daemon-frame-capture/`

#### Scenario: Diretório de build alternativo

- **WHEN** o build nativo é executado com `BUILD_DIR` apontando para outro diretório
- **THEN** todos os artefatos ficam nesse diretório e a raiz de `daemon-frame-capture/` permanece sem artefatos gerados

#### Scenario: Limpeza

- **WHEN** `clean` é executado
- **THEN** o diretório de build inteiro é removido e os arquivos de fonte permanecem intactos

### Requirement: Empacotamento como extensão de runtime Flatpak

A camada SHALL ser empacotável como a extensão de runtime Flatpak `org.freedesktop.Platform.VulkanLayer.MontricsCapture` no ramo `26.08`, com runtime `org.freedesktop.Platform`, SDK `org.freedesktop.Sdk`, prefixo de instalação `/usr/lib/extensions/vulkan/MontricsCapture` e um manifest versionado consumível por `flatpak-builder`.

#### Scenario: Build da extensão

- **WHEN** o manifest versionado é processado por `flatpak-builder`
- **THEN** o repositório local resultante exporta o ref da extensão `org.freedesktop.Platform.VulkanLayer.MontricsCapture` no ramo `26.08`

#### Scenario: Prefixo instalado

- **WHEN** a extensão é instalada a partir do repositório local e inspecionada
- **THEN** todos os arquivos ficam sob `/usr/lib/extensions/vulkan/MontricsCapture` e nada é escrito no prefixo do app que a consome

### Requirement: Layout da extensão por arquitetura

A extensão SHALL instalar o shim, a biblioteca de hooks OpenGL e a layer Vulkan em `lib/x86_64-linux-gnu/` e em `lib/i386-linux-gnu/` — sem sufixo `_32` em nenhum nome —, o wrapper de ativação em `bin/` e os manifestos Vulkan em `share/vulkan/implicit_layer.d/`, mantendo shim e biblioteca OpenGL no mesmo diretório em cada arquitetura.

#### Scenario: Arquitetura de 64 bits

- **WHEN** o conteúdo instalado da extensão é listado
- **THEN** `lib/x86_64-linux-gnu/` contém `libmontrics_capture_shim.so`, `libmontrics_capture_gl.so` e `libmontrics_capture_vk.so`

#### Scenario: Arquitetura de 32 bits sem sufixo

- **WHEN** o conteúdo instalado da extensão é listado
- **THEN** `lib/i386-linux-gnu/` contém `libmontrics_capture_shim.so`, `libmontrics_capture_gl.so` e `libmontrics_capture_vk.so`, sem nenhum nome com sufixo `_32`

#### Scenario: Biblioteca OpenGL adjacente ao shim

- **WHEN** um processo de 32 bits carrega o shim instalado pela extensão
- **THEN** a biblioteca de hooks OpenGL de 32 bits do mesmo diretório é carregada e a captura de quadros funciona

### Requirement: Manifestos Vulkan da extensão com caminho absoluto

Os manifestos Vulkan instalados pela extensão SHALL declarar `library_path` absoluto para a biblioteca da própria arquitetura dentro do prefixo da extensão, SHALL manter `functions` com `vkNegotiateLoaderLayerInterfaceVersion` e os blocos `enable_environment` e `disable_environment` da camada, e SHALL NOT depender de caminho relativo ao manifesto.

#### Scenario: Manifesto de 64 bits

- **WHEN** o manifesto de 64 bits da extensão é lido
- **THEN** `library_path` é `/usr/lib/extensions/vulkan/MontricsCapture/lib/x86_64-linux-gnu/libmontrics_capture_vk.so`

#### Scenario: Manifesto de 32 bits

- **WHEN** o manifesto de 32 bits da extensão é lido
- **THEN** `library_path` é `/usr/lib/extensions/vulkan/MontricsCapture/lib/i386-linux-gnu/libmontrics_capture_vk.so`

#### Scenario: Opt-in preservado na extensão

- **WHEN** um processo Vulkan é iniciado sem `MONTRICS_CAPTURE_ENABLE=1` e sem `MONTRICS_CAPTURE_DISABLE=1`
- **THEN** a layer da extensão não é carregada e nenhum datagrama é emitido

### Requirement: Wrapper de lançamento da extensão

A extensão SHALL instalar em `bin/` um wrapper de ativação do shim OpenGL que compõe o `LD_PRELOAD` com o caminho absoluto do shim da extensão mantendo o token literal `$LIB`, preservando valor e ordem das entradas pré-existentes, sem duplicar o caminho, exportando `MONTRICS_CAPTURE_GL_ENABLE=1` e substituindo a si mesmo pelo comando recebido.

#### Scenario: Caminho absoluto com token preservado

- **WHEN** o wrapper da extensão é invocado
- **THEN** o `LD_PRELOAD` exportado contém `/usr/lib/extensions/vulkan/MontricsCapture/$LIB/libmontrics_capture_shim.so` com o token `$LIB` literal, sem expansão pelo shell do wrapper

#### Scenario: Entradas pré-existentes preservadas

- **WHEN** o wrapper é invocado em um ambiente cujo `LD_PRELOAD` já contém entradas pré-existentes (por exemplo, o overlay do Steam)
- **THEN** o `LD_PRELOAD` do processo resultante contém as entradas originais na mesma ordem, seguidas exatamente uma vez do caminho do shim da extensão

#### Scenario: Caminho já presente

- **WHEN** o wrapper é invocado em um ambiente cujo `LD_PRELOAD` já contém o caminho do shim da extensão
- **THEN** o `LD_PRELOAD` do processo resultante permanece inalterado, com uma única ocorrência do caminho

#### Scenario: Comando executado no lugar do wrapper

- **WHEN** o wrapper é invocado com um comando como argumentos
- **THEN** o processo resultante executa esse comando com `MONTRICS_CAPTURE_GL_ENABLE=1` no ambiente e o wrapper não permanece como processo pai intermediário

### Requirement: Ativação no Steam Flatpak por launch option

A extensão SHALL ser ativável no Steam Flatpak somente por launch option do jogo — `MONTRICS_CAPTURE_ENABLE=1 %command%` para Vulkan e o caminho absoluto do wrapper da extensão para OpenGL —, sem exigir instalação de arquivos dentro do prefixo do app nem alteração de arquivos do próprio Steam.

#### Scenario: Vulkan por launch option

- **WHEN** um jogo Vulkan do Steam Flatpak é iniciado com a launch option `MONTRICS_CAPTURE_ENABLE=1 %command%` e a extensão instalada
- **THEN** a layer da extensão é carregada pelo loader do runtime e os presents emitem datagramas

#### Scenario: OpenGL por caminho absoluto

- **WHEN** um jogo OpenGL do Steam Flatpak é iniciado com a launch option `/usr/lib/extensions/vulkan/MontricsCapture/bin/montrics-capture-gl %command%`
- **THEN** o shim da extensão é pré-carregado e as trocas de buffer emitem datagramas, sem depender de o diretório `bin/` da extensão estar no `PATH` do Steam

#### Scenario: Prefixo do app intocado

- **WHEN** a extensão é instalada e um jogo é iniciado com qualquer uma das launch options
- **THEN** nenhum arquivo é criado ou alterado dentro do prefixo do app Steam

### Requirement: Instalação nativa restrita ao host

O script de instalação nativa SHALL ler os artefatos do diretório de build e instalar manifestos, bibliotecas e wrapper apenas nos diretórios próprios do usuário no host, e SHALL NOT ler, criar, alterar nem remover nenhum arquivo sob `~/.var/app/com.valvesoftware.Steam`.

#### Scenario: Prefixo do Steam existente

- **WHEN** o script de instalação é executado com o prefixo do Steam Flatpak presente
- **THEN** nenhum arquivo desse prefixo é criado, alterado ou removido, e a instalação ocorre apenas nos diretórios do usuário no host

#### Scenario: Instalação sem artefatos

- **WHEN** o script é executado com `--install-only` e os artefatos não estão no diretório de build
- **THEN** o script falha com erro que aponta o diretório de build onde os artefatos deveriam estar

#### Scenario: Somente build

- **WHEN** o script é executado com `--build-only`
- **THEN** os artefatos são compilados no diretório de build e nenhum arquivo é instalado

### Requirement: Saída do build da extensão fora da árvore versionada

Todo artefato gerado pelo build da extensão — diretório de build, estado e repositório local do `flatpak-builder` — SHALL ficar sob o diretório de build ignorado pelo controle de versão, e a árvore versionada SHALL NOT receber binários, objetos nem repositório Flatpak.

#### Scenario: Build da extensão concluído

- **WHEN** o build da extensão termina
- **THEN** diretório de build, estado e repositório local estão sob o diretório ignorado pelo controle de versão e nenhum artefato gerado aparece como arquivo versionado

#### Scenario: Definições versionadas

- **WHEN** a árvore versionada é inspecionada
- **THEN** manifest, manifestos Vulkan e wrapper da extensão estão versionados, e não há binário, objeto ou repositório Flatpak entre eles

### Requirement: Documentação de uso e de limpeza manual do prefixo do Steam

A documentação da camada SHALL descrever o build e a instalação da extensão, as launch options de ativação e a remoção manual dos resíduos de instalações antigas no prefixo do Steam Flatpak, listando os nomes atuais e legados e preservando os arquivos do próprio Steam (`steamoverlay_*`, `steamfossilize_*`).

#### Scenario: Resíduos listados

- **WHEN** a documentação da camada é lida
- **THEN** ela lista, sob o prefixo do Steam Flatpak, `montrics_capture*.json`, `montrics_telemetry*`, `montrics-capture-gl`, `montrics-gl`, os diretórios `lib/montrics-capture` e `lib/montrics`, `pcmon_*` e `libVkLayer_pcmon*`/`libVkLayer_montrics*`

#### Scenario: Arquivos do Steam preservados

- **WHEN** a remoção manual é executada conforme a documentação
- **THEN** os arquivos `steamoverlay_*` e `steamfossilize_*` permanecem intactos

#### Scenario: Ativação documentada

- **WHEN** a documentação da camada é lida
- **THEN** ela traz as duas launch options do Steam Flatpak, com o caminho absoluto do wrapper da extensão

### Requirement: Layout de sistema do pacote montrics-daemon-frame-capture

O pacote `montrics-daemon-frame-capture` SHALL instalar `/usr/bin/montrics-capture-gl`, os manifestos Vulkan em `/usr/share/vulkan/implicit_layer.d/montrics_capture.json` (64 bits) e `montrics_capture_32.json` (32 bits), e as bibliotecas `libmontrics_capture_shim.so`, `libmontrics_capture_gl.so` e `libmontrics_capture_vk.so` de 64 e 32 bits sob `/usr/lib/montrics-capture/`.

#### Scenario: Manifestos Vulkan de sistema com caminhos válidos

- **WHEN** os manifestos em `/usr/share/vulkan/implicit_layer.d/montrics_capture.json` e `montrics_capture_32.json` são lidos
- **THEN** cada manifesto aponta `library_path` para `libmontrics_capture_vk.so` da respectiva arquitetura sob `/usr/lib/montrics-capture/`, mantendo `functions`, `enable_environment` (`MONTRICS_CAPTURE_ENABLE=1`) e `disable_environment` (`MONTRICS_CAPTURE_DISABLE=1`)

#### Scenario: Bibliotecas de 32 e 64 bits adjacentes sem sufixo _32

- **WHEN** os diretórios de 64 bits e 32 bits sob `/usr/lib/montrics-capture/` são inspecionados
- **THEN** cada arquitetura contém `libmontrics_capture_shim.so`, `libmontrics_capture_gl.so` e `libmontrics_capture_vk.so` no mesmo diretório, permitindo ao shim carregar `libmontrics_capture_gl.so` adjacente

### Requirement: Compatibilidade de $LIB entre Debian e Fedora

O wrapper `/usr/bin/montrics-capture-gl` SHALL usar `/usr/lib/montrics-capture/$LIB/libmontrics_capture_shim.so` preservando o token literal `$LIB`, e `/usr/lib/montrics-capture/` SHALL prover caminhos válidos para `$LIB` tanto em Debian/Ubuntu (`lib/x86_64-linux-gnu` e `lib/i386-linux-gnu`) quanto em Fedora/RHEL (`lib64` e `lib`).

#### Scenario: Resolução em sistemas multiarch Debian e Ubuntu

- **WHEN** um processo de 64 bits ou 32 bits resolve `/usr/lib/montrics-capture/$LIB/libmontrics_capture_shim.so` com `$LIB` expandido para `lib/x86_64-linux-gnu` ou `lib/i386-linux-gnu`
- **THEN** ambos os caminhos apontam para a variante ELF correspondente do shim e da biblioteca OpenGL adjacente

#### Scenario: Resolução em sistemas multilib Fedora e RHEL

- **WHEN** um processo de 64 bits ou 32 bits resolve `/usr/lib/montrics-capture/$LIB/libmontrics_capture_shim.so` com `$LIB` expandido para `lib64` ou `lib`
- **THEN** `/usr/lib/montrics-capture/lib64/` aponta para as bibliotecas de 64 bits e `/usr/lib/montrics-capture/lib/` expõe as bibliotecas de 32 bits sem conflitar com os subdiretórios multiarch

### Requirement: Preservação do install.sh local e da extensão Flatpak

A adição do empacotamento `.deb`/`.rpm` SHALL NOT alterar o comportamento nem os destinos de `daemon-frame-capture/install.sh`, do wrapper local `daemon-frame-capture/montrics-capture-gl` nem o comportamento funcional da extensão Flatpak, que SHALL residir sob `daemon-frame-capture/packaging/flatpak/`.

#### Scenario: Instalação local via install.sh inalterada

- **WHEN** `daemon-frame-capture/install.sh` e os testes de `daemon/tests/test_frame_capture_wrapper.py` são executados
- **THEN** a instalação local continua usando `~/.local/` e todos os testes do wrapper local passam sem alteração de contrato

#### Scenario: Extensão Flatpak preservada sob packaging/flatpak/

- **WHEN** os arquivos sob `daemon-frame-capture/packaging/flatpak/` e as referências em `Makefile` e `daemon-frame-capture/Makefile` são inspecionados
- **THEN** o manifest (`sources[0].path: ../..`), o wrapper e os manifestos Vulkan da extensão Flatpak mantêm exatamente o mesmo build e conteúdo instalado
