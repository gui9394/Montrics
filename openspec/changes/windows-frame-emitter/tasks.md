## 1. Ponte

- [x] 1.1 Traduzir CSV do PresentMon 1 e 2 para `{"pid","seq","t_ns"}`, pulando shell, quadro não exibido e `t_ns` que não avança. Não editar `frame/frame_udp.py`.
- [x] 1.2 Expor `python -m montrics_daemon.frame_bridge` com `--presentmon`, `--process-name`, `127.0.0.1` e porta `9881`.

## 2. Verificação

- [x] 2.1 Cobrir os dois CSVs com pytest, sem executar o PresentMon.
- [x] 2.2 `pytest daemon/tests`: 229 passed, 17 skipped.

## 3. Origem por foco

- [x] 3.1 Criar `frame_bridge/selection.py` com a escolha por foco, piso de 4 quadros, mesmo executável e desempate de 90%.
- [x] 3.2 Consultar a janela em primeiro plano em `frame_bridge/__main__.py` e emitir só a origem.
- [x] 3.3 Cobrir os cenários de origem com pytest e rodar `pytest daemon/tests`: 253 passed, 17 skipped.
- [x] 3.4 Conferir no Windows com o PresentMon que a origem segue o foco. Visto em 2026-12-27: `foco=jogo.exe | origem=jogo.exe 138 q/s (em foco) | outros: orca.exe 47`; com o Orca em foco, a origem foi o `orca.exe`.
- [x] 3.5 Escrever na saída de erro o foco, a origem e as taxas, uma vez por segundo.
