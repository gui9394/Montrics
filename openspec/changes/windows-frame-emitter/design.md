## Context

O contrato de um quadro é o JSON de uma linha com `pid`, `seq` e `t_ns`, inteiros não negativos. O daemon só aceita o delta quando `seq` é o anterior mais um e o delta cabe em 250 ms. No Linux quem emite isso é a `daemon-frame-capture`. No Windows o PresentMon já observa presents de DirectX, OpenGL e Vulkan.

## Goals / Non-Goals

**Goals:**

- Traduzir uma linha de CSV do PresentMon 1 (`TimeInSeconds`, `Dropped`) ou 2 (`CPUStartQPC`, `DisplayedTime`) no mesmo datagrama.
- Ignorar o compositor e o shell, para o desktop não publicar FPS o tempo todo.
- Deixar o processo fora do daemon.
- Publicar o FPS do aplicativo em foco e, sem ele, o do processo com mais quadros.

**Non-Goals:**

- Calcular FPS na ponte. Isso continua no `FrameUdpProvider`.
- Embarcar o binário do PresentMon.
- Detectar tela cheia.
- Levar o foco ao daemon ou mudar o datagrama.

## Decisions

1. **Sidecar, não thread do daemon.** O comando é `python -m montrics_daemon.frame_bridge`. Falha ao abrir o PresentMon encerra esse processo e não o daemon.
2. **`seq` conta os quadros exibidos de cada `pid`, começando em 1.** Um quadro descartado não entra na contagem. Um quadro exibido e não emitido entra, e o salto faz o daemon reiniciar a linha de base em vez de medir a pausa como um quadro lento.
3. **`t_ns` vem de `TimeInSeconds` ou de `CPUStartQPC` dividido pela frequência do `QueryPerformanceFrequency`.** Um `t_ns` que não avança é ignorado.
4. **Quadro não exibido fica de fora.** `Dropped` `1` no CSV v1, `DisplayedTime` `NA` no CSV v2. `--exclude_dropped` já pede isso ao PresentMon; o filtro continua na ponte.
5. **Lista de exclusão do shell.** Sem `--process-name`, `dwm.exe` e os processos do shell não geram datagrama. Com o nome, só esse executável passa.
6. **A escolha fica na ponte.** Só ela vê todos os processos e pode perguntar ao Windows a janela em primeiro plano (`GetForegroundWindow`). O `FrameUdpProvider`, o datagrama e o Linux não mudam. A lógica está em `selection.py`, sem chamadas ao Windows, para ser testada no CI.
7. **Foco exige 4 quadros no último segundo.** O daemon descarta intervalos acima de 250 ms, então menos que isso não vira FPS. Sem esse piso, um editor parado em foco mostraria 0 com um jogo rodando no outro monitor.

## Risks / Trade-offs

- [Dois jogos ao mesmo tempo] → vale o que está em foco; sem foco, o de mais quadros. `--process-name` fixa um.
- [O console do Montrics em foco] → se o terminal redesenhar 4 vezes por segundo ou mais, o FPS mostrado é o dele, não o do jogo no outro monitor. É a regra pedida.
- [Aplicativo UWP] → a janela pertence ao `ApplicationFrameHost.exe`, então o foco não é reconhecido e vale o processo com mais quadros.
- [PresentMon bufferiza a stdout] → o FPS pode atrasar alguns quadros. A ponte lê linha a linha; não controla o flush do PresentMon.
- [Várias swapchains no mesmo `pid`] → os presentes se intercalam numa sequência só. O caso comum é uma swapchain de jogo.

## Migration Plan

Quem roda o daemon no Windows passa a iniciar a ponte com o PresentMon instalado à parte. Quem está no Linux não muda o launch do jogo.

## Open Questions

Nenhuma.
