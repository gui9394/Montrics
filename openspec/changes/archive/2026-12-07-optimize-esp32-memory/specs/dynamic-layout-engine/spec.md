## ADDED Requirements

### Requirement: Fallback seguro de fonte padrão e ordem de liberação de recursos
O firmware SHALL liberar os objetos LVGL da tela ativa antes de desalocar buffers de fontes dinâmicas e ícones durante troca de layout ou retorno à splash, e SHALL utilizar uma fonte embutida válida como fallback caso um layout não carregue fontes dinâmicas.

#### Scenario: Layout sem fontes dinâmicas carregadas
- **WHEN** um `layout_config` é processado sem seção `fonts` ou sem nenhuma fonte dinâmica válida
- **THEN** os widgets `label` recebem a fonte padrão embutida válida do firmware em vez de ponteiro nulo

#### Scenario: Substituição de layout em execução
- **WHEN** um novo `layout_config` chega enquanto outro layout já está renderizado na tela
- **THEN** o firmware limpa os objetos LVGL da tela ativa antes de liberar os descritores de fontes e ícones antigos para evitar ponteiros pendentes e reduzir fragmentação de heap
