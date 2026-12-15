# Spec Delta

## ADDED Requirements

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
