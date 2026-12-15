# Design

## Context

O wrapper `daemon-frame-capture/montrics-capture-gl` é um script POSIX `sh`
que compõe `LD_PRELOAD` a partir de `$HOME` e do valor herdado, e termina em
`exec "$@"` (ver `daemon-frame-capture/montrics-capture-gl`). A correção do
bloqueio GL — shim acrescentado ao **final** do `LD_PRELOAD` herdado do Steam,
em vez de anteposto — está aplicada e validada em jogo, mas não tem spec nem
teste (ver `daemon-frame-capture/ACCEPTANCE.md`, seção "Causa raiz e correção
do bloqueio GL"). O daemon sobe por `service/daemon.py` com logs de
`logging` em stdout (`Successfully connected to device on port …`,
`Device info: …`, `Entering SerialDevice worker loop.`, `Montrics Daemon
running. Press Ctrl+C to exit.`) e a serial é acessada por
`service/device/serial_device.py`, que pode gravar rotação na placa quando
`screen_rotation` diverge (`_send_rotation_config_if_needed`). O smoke exige
hardware real, então é manual; a suíte pytest existente não pode depender de
`/dev/ttyUSB0`.

## Goals / Non-Goals

**Goals:**

- Travar, em teste automatizado que roda em segundos sem hardware, o
  comportamento observável do wrapper especificado no delta de
  `frame-capture-layer`.
- Fornecer um runbook reproduzível do smoke do daemon com a serial, com
  critérios objetivos de passagem/falha por linha de log, e um lugar
  determinado para registrar a evidência.

**Non-Goals:**

- Provar o carregamento real do shim (a biblioteca `dso` e os hooks GL):
  isso exige processo gráfico e já está coberto pelo aceite em jogo.
- Automatizar o smoke (serial, placa e jogos são ambientes de bancada).
- Alterar o wrapper, o daemon, o firmware ou qualquer configuração do
  usuário (ver "Out of Scope" no proposal).

## Decisions

### D1. Teste black-box por subprocess com `HOME` temporário e filho observador

O teste (`service/tests/test_frame_capture_wrapper.py`, estilo
`unittest.TestCase` como `service/tests/test_vulkan_layer.py`) executa o
arquivo `daemon-frame-capture/montrics-capture-gl` real via `subprocess.run`
em um `tempfile.TemporaryDirectory` usado como `HOME`, e usa como comando um
filho observador que expõe o estado: `printenv LD_PRELOAD
MONTRICS_CAPTURE_GL_ENABLE` para o ambiente resultante e `sh -c 'echo $PPID'`
para a substituição de processo. Como o caminho do shim é derivado de `$HOME`,
aponta para o diretório temporário e o shim **real** (instalado em
`$HOME/.local/lib/montrics-capture/...`) nunca é carregado — o carregador
dinâmico do filho tenta um caminho inexistente e segue em frente.

Alternativas rejeitadas: *sourcing* do script no processo de teste (o wrapper
termina em `exec`, o que mataria o runner) e *parse* textual do script
(testaria o texto, não o comportamento).

Consequência aceita: o `ld.so` do filho observador pode emitir
`ERROR: ld.so: object … cannot be loaded` no stderr (caminho sob o `HOME`
temporário não existe). O teste ignora o stderr do filho; o critério é o
`LD_PRELOAD` observado, não a saída do carregador.

### D2. Como cada comportamento é observado

- **Append preservando ordem**: entrada com
  `LD_PRELOAD=/opt/steam/steamrt64/gameoverlayrenderer.so:/opt/steam/steamrt32/gameoverlayrenderer.so`;
  o valor lido do filho precisa terminar com `:$SHIM` e manter o prefixo
  idêntico.
- **Idempotência**: entrada cujo `LD_PRELOAD` já contém exatamente o caminho
  do shim; o valor precisa sair byte a byte igual, com uma única ocorrência.
- **Ausente/vazio**: sem `LD_PRELOAD` e com `LD_PRELOAD=`; em ambos o valor
  precisa ser exatamente o caminho do shim, sem `:` inicial/residual.
- **Token `$LIB` literal**: o valor precisa conter a substring literal
  `$LIB` (o filho `printenv` não expande variáveis, e o `ld.so` não expande
  para o caminho inexistente sob o `HOME` temporário).
- **`MONTRICS_CAPTURE_GL_ENABLE`**: o filho reporta o valor `1`.
- **`exec "$@"`**: `sh -c 'echo $PPID'` invocado pelo wrapper precisa reportar
  o PID do processo de teste — se o wrapper permanecesse como shell pai, o
  PPID reportado seria o do wrapper.

### D3. Smoke manual como runbook em `docs/serial-smoke.md`, evidência em `ACCEPTANCE.md`

O procedimento (pré-condições, comando com prazo, critérios de passagem/falha)
vira documento durável em `docs/` (ao lado de `service-architecture.md`), não
um teste pytest: exige `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0`
(→ `/dev/ttyUSB0`) conectado, `config.yml` do usuário com `frame_udp`/9881 e
layout `grid_6_320x240`, e porta 9881 livre. Execução por tempo limitado
(`cd service && timeout --signal=TERM 15s .venv/bin/python daemon.py`) para
não deixar o daemon rodando. A evidência (linhas de log observadas, duração,
resultado) é registrada em `daemon-frame-capture/ACCEPTANCE.md`, que já é o
registro de aceite do stack de captura.

Ponto de cuidado no runbook: `_send_rotation_config_if_needed` grava
`screen_rotation` na placa quando o `config.yml` diverge do valor reportado no
`Device info`. O runbook manda conferir essa divergência **antes** de subir o
daemon, para não persistir rotação não intencional na placa.

Alternativa rejeitada: registrar o smoke apenas no `tasks.md` da change — o
conteúdo se perde no arquivamento e o próximo mantenedor não teria runbook.

### D4. Suíte e runner inalterados

O teste entra em `service/tests/` e roda com o runner existente
(`make daemon-tests` = `poetry -C service run pytest tests`); nenhuma
dependência nova, nenhum fixture/conftest novo (o arquivo é autossuficiente,
como `test_vulkan_layer.py`).

## Risks / Trade-offs

- [O teste executa `/bin/sh` e depende de `ld.so` do host] → O comportamento
  verificado é o do script POSIX; o runner do CI já exige Linux (alvo
  declarado do projeto). O aviso de `ld.so` no stderr do filho é ignorado por
  design (D1).
- [Regressão real encontrada no wrapper ao rodar o teste novo] → A task
  permite correção mínima do wrapper dentro do comportamento especificado;
  qualquer desvio além disso volta para decisão do usuário.
- [Smoke pode gravar rotação na placa] → Runbook exige conferência prévia de
  `screen_rotation` vs. `Device info` (D3) e prazo curto de execução.
- [Serial instability (dmesg, cabo, baud)] → Critérios de falha explícitos no
  runbook (`Handshake failed`, `Could not connect`) transformam falha
  intermitente em re-execução documentada, não em falso positivo.

## Migration Plan

Nenhuma migração: adição de teste e documento. Para reverter, remover
`service/tests/test_frame_capture_wrapper.py` e `docs/serial-smoke.md`.

## Open Questions

- Alinhamento editorial pendente (fora do escopo desta change, decisão do
  usuário): a spec `opengl-telemetry-shim` e o `README.md` raiz ainda
  descrevem o caminho antigo (`MONTRICS_GL_ENABLE`, wrapper `montrics-gl`
  "prependendo" o shim antigo `libmontrics_gl.so`). Se o usuário quiser,
  isso vira change separada de atualização de docs/specs antigos; nada aqui
  pressupõe qual texto está "correto".
