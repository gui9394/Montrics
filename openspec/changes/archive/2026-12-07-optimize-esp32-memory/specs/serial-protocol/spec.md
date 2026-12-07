## ADDED Requirements

### Requirement: Sinalização explícita de falha de alocação no `layout_ack`
Quando o carregamento de fontes, ícones ou widgets de `layout_config` falhar por memória insuficiente no ESP32, o firmware SHALL retornar `status: "error"` com `message` descritiva e `free_heap` no pacote `layout_ack`.

#### Scenario: Falha ao alocar buffer de fonte ou ícone durante `layout_config`
- **WHEN** a alocação de memória para uma fonte dinâmica ou ícone retorna erro durante o processamento de `layout_config`
- **THEN** o firmware aborta a carga parcial ou sinaliza `status: "error"` e `message` no `layout_ack` enviado ao host

## MODIFIED Requirements

### Requirement: Configuração dinâmica de rotação e watchdog de inatividade
O firmware SHALL responder a `config` com `screen.rotation` (`landscape`, `landscape_inverted`, `portrait`, `portrait_inverted`) aplicando imediatamente via hardware, persistindo em NVS quando `save` for verdadeiro e realinhando os widgets já carregados na tela sem manter cópia duplicada do documento de layout em RAM; após 2 segundos sem tráfego serial, o firmware SHALL entrar em modo *sleep* preservando a árvore LVGL carregada para retomada imediata ao receber `wake` ou novos pacotes `data`.

#### Scenario: Timeout de inatividade no ESP32
- **WHEN** a tela de splash inicial já terminou e nenhum dado serial chega por mais de `2000` ms
- **THEN** o firmware chama `UI_Sleep()`, desliga o backlight, limpa a GRAM física do display e, ao receber novo pacote `data` ou `wake`, reativa o backlight e atualiza a árvore LVGL existente sem reconstruir o layout a partir de um cache JSON duplicado

#### Scenario: Mudança de rotação com layout já carregado
- **WHEN** o firmware recebe `config` alterando `screen.rotation` enquanto um layout já está ativo na tela
- **THEN** o firmware atualiza a rotação do driver de display, realinha os widgets existentes e invalida a tela sem exigir cópia residente do `JsonDocument` do layout
