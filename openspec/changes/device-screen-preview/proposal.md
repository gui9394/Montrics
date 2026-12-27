## Why

O layout `default_320x240` gravava "Intel i5 11600K" e "AMD RX 6600XT" no YAML. Essa tela não é a máquina de quem roda o daemon. Também faltava um modo de ver o display no console, sem gerar uma imagem.

## What Changes

- `cpu.name` e `gpu.name` entram no pacote, lidos do host e limitados a 20 caracteres.
- Os subtítulos desse layout passam de texto fixo para `value: cpu.name` e `value: gpu.name`.
- `python -m montrics_daemon.preview` redesenha CPU, RAM, GPU e FPS no console. Não gera PNG e não abre janela.
- O comando escuta o UDP de quadros e inicia o PresentMon no Windows quando o executável existe. Sem ele, o FPS fica `0`.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

- `telemetry-collection`: o payload de CPU e GPU passa a incluir `name`.
- `dynamic-layout-engine`: o layout 320x240 deixa de fixar o modelo, e o comando de console mostra o pacote desta máquina.

## Impact

- Código: `hardware_monitor/names.py`, provedores de CPU e GPU, `preview.py` e `device-layout/default_320x240/layout.yml`.
- O firmware já imprime string em label. O daemon encurta o nome para o rótulo não alcançar a coluna do clock. Não há mudança de firmware.
- `scripts/preview_layout.py` segue como PNG de exemplo, com números de demonstração.

## Out of scope

- Abrir a serial, gravar o firmware ou aumentar o buffer de texto do firmware.
- Escutar `9881` ou ler o FPS agregado por outro processo.
- Trocar os títulos `CPU`, `GPU` e `Framerate`, que não são modelo de hardware.
- Gerar PNG ou janela como forma de rodar o display.
