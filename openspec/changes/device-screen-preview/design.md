## Context

O subtítulo do layout 320x240 era `text:` estático. O firmware só atualiza label que tem `value`. O daemon já publica o pacote `data` e pode continuar dono da porta UDP 9881.

## Goals / Non-Goals

**Goals:**

- O nome de CPU e GPU no display acompanha o host.
- Um comando mostra esses blocos no console, atualizando no intervalo do device.

**Non-Goals:**

- Imagem, janela, serial, ou segunda escuta de quadros.

## Decisions

1. **`name` no mesmo monitor.** `cpu.name` e `gpu.name` viajam no pacote que o CYD já consome. O layout troca `text` por `value`.
2. **Origem do nome.** No Windows a CPU sai de `ProcessorNameString`. No Linux, de `model name` em `/proc/cpuinfo`. A GPU NVIDIA sai de `nvmlDeviceGetName`. A AMD no Linux usa `product_name` no sysfs; sem ele, a tabela `amdgpu.ids` do libdrm e, por último, `AMD GPU`. Nos outros casos, sem leitura o campo fica vazio.
3. **20 caracteres.** O buffer do firmware aceita 31, mas o rótulo de 14 px alcança a coluna do clock por volta de 146 px. Palavras de marca (`GeForce`, `Radeon`, `Core`) saem só quando o nome não cabe.
4. **Console, não PNG.** `python -m montrics_daemon.preview` reescreve o terminal com os blocos do layout. A primeira leitura só arma CPU e rede. `--once` imprime uma vez. O monitor `frame_udp` escuta a porta do config. No Linux os quadros chegam da `daemon-frame-capture`. No Windows o comando inicia a ponte do PresentMon e a encerra no `Ctrl+C`. Se o Windows recusar a sessão, o console diz que falta administrador. O comando não pede elevação sozinho. Uma leitura vazia não zera o FPS na hora: o último valor fica até `stale_timeout`.

## Risks / Trade-offs

- [Nome longo demais para a largura de 320 px] → Corte em 20 caracteres depois de tirar as palavras de marca. O fim de um nome raro pode ficar de fora.
- [FPS do console fica 0 com o daemon no ar] → Este processo não lê o agregador do outro. O FPS do CYD continua no daemon.
- [PNG de exemplo ainda tem modelos de demonstração] → Isso é o dataset de `scripts/preview_layout.py`, no mesmo papel do `cpu.use: 45`. O comando de console não usa esse dataset.

## Migration Plan

Quem já tem o layout antigo no CYD recebe o YAML novo no próximo handshake. Sem a placa conectada, nada é gravado na flash.

## Open Questions

Nenhuma.
