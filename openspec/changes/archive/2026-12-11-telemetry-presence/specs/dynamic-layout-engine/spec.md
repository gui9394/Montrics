# Spec Delta

## ADDED Requirements

### Requirement: Gap real para série de monitor indisponível

Séries de `chart` e `chart_multi` cujo monitor esteja marcado como indisponível em `_status` SHALL receber `LV_CHART_POINT_NONE`, produzindo descontinuidade na curva, em vez de plotar zero ou congelar o eixo temporal. A autoescala SHALL ignorar pontos `NONE` e as séries de monitores disponíveis SHALL continuar plotando normalmente no mesmo pacote.

#### Scenario: GPU expira e séries viram gap

- **WHEN** `_status.gpu` é `false` e o pacote ainda traz `gpu` com valores zerados
- **THEN** as séries vinculadas a `gpu.*` recebem `LV_CHART_POINT_NONE` e as demais séries do mesmo gráfico plotam seus valores normalmente

#### Scenario: Autoescala ignora pontos de gap

- **WHEN** um gráfico com `auto_scale: true` contém pontos `NONE` no histórico
- **THEN** o cálculo de faixa considera apenas pontos efetivamente plotados, sem tratar o gap como zero

#### Scenario: Recuperação após gap

- **WHEN** `_status.gpu` volta a `true`
- **THEN** as séries de `gpu` retomam a plotagem, mantendo o trecho anterior como descontinuidade visual

#### Scenario: Zero real não é confundido com ausência

- **WHEN** `_status.gpu` é `true` e `gpu.use` vale `0`
- **THEN** a série plota `0` normalmente, sem gerar gap
