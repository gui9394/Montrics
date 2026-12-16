# Spec Delta

## ADDED Requirements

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
