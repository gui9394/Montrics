# Proposal

## Why

O wrapper `daemon-frame-capture/montrics-capture-gl` é o único ponto de ativação
da captura OpenGL e já foi palco de um bloqueio grave: com o shim **anteposto**
ao `LD_PRELOAD` herdado do Steam, o `steam-launch-wrapper` girava em ~99,6% de
CPU sem chegar às constructors do shim (causa raiz e correção registradas em
`daemon-frame-capture/ACCEPTANCE.md`). O comportamento correto — acrescentar o
shim ao **final** do `LD_PRELOAD`, sem duplicar em invocações repetidas,
preservando o token literal `$LIB` — hoje não é especificado nem testado: nada
impede uma regressão silenciosa no wrapper em manutenções futuras. Além disso, o
provedor `frame_udp` foi validado ponta a ponta apenas via
`FrameUdpProvider`/`FrameAggregator` no processo de aceite; o daemon completo
nunca subiu com a serial nesta rodada, então falta uma verificação ponta a ponta
do daemon real com o monitor de frames configurado.

## What Changes

- **Spec delta em `frame-capture-layer`**: novo requirement que formaliza o
  comportamento observável do wrapper de ativação do shim OpenGL
  (`daemon-frame-capture/montrics-capture-gl`): acrescentar o caminho do shim ao
  final de um `LD_PRELOAD` existente preservando valor e ordem (ex.: depois do
  `gameoverlayrenderer.so` do Steam), não duplicar o shim quando já presente,
  resultar apenas no shim quando `LD_PRELOAD` está ausente ou vazio, manter o
  token literal `$LIB` no valor exportado, exportar `MONTRICS_CAPTURE_GL_ENABLE=1`
  e substituir a si mesmo pelo comando recebido (`exec "$@"`).
- **Teste de regressão automatizado** em `service/tests/test_frame_capture_wrapper.py`
  (padrão `unittest` de `service/tests/test_vulkan_layer.py`): executa o wrapper
  real via subprocess com `HOME` temporário e um filho observador
  (`printenv`/`sh -c`) que expõe o ambiente resultante, sem carregar o shim real;
  cobre os seis comportamentos acima, incluindo o caso histórico do
  `gameoverlayrenderer.so`. Roda na suíte existente
  (`make daemon-tests` / `poetry -C service run pytest tests`).
- **Smoke test manual do daemon com a serial**, documentado como runbook em
  `docs/serial-smoke.md`: pré-condições (device
  `/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` → `/dev/ttyUSB0`,
  `~/.config/Montrics/config.yml` com monitor `frame_udp` porta `9881` e layout
  `layouts/grid_6_320x240/layout.yml`, porta livre, nenhum daemon rodando),
  execução por tempo limitado (`timeout --signal=TERM 15s`) e critérios de
  passagem/falha por linhas de log. Não entra na suíte automatizada
  (`manual: yes`); a evidência é registrada em `daemon-frame-capture/ACCEPTANCE.md`.

Não há mudança de comportamento do wrapper, da camada de captura ou do daemon:
o teste trava o comportamento atual; a correção do append já foi aplicada e
validada em jogo.

## Capabilities

### New Capabilities
- nenhuma.

### Modified Capabilities
- `frame-capture-layer`: novo requirement "Ativação do shim OpenGL pelo wrapper
  de lançamento", que especifica a composição de `LD_PRELOAD` (append
  preservando valor/ordem, idempotência, caso vazio/ausente), o token `$LIB`
  literal, o export de `MONTRICS_CAPTURE_GL_ENABLE=1` e a substituição de
  processo pelo comando recebido. Os demais requirements da capability não
  mudam.

## Impact

- **Código**: nenhum arquivo de produção deve mudar. `service/tests/` ganha um
  teste novo; `daemon-frame-capture/montrics-capture-gl` só pode ser tocado se o
  teste de regressão expuser desvio do comportamento travado (correção mínima).
- **Docs**: novo runbook `docs/serial-smoke.md`; resultado do smoke registrado em
  `daemon-frame-capture/ACCEPTANCE.md`.
- **Dependências**: nenhuma nova; o teste usa apenas stdlib (`subprocess`,
  `tempfile`) e o runner pytest já existente.
- **Hardware**: o smoke manual exige a placa ESP32-2432S028 conectada via
  `/dev/ttyUSB0`; a suíte automatizada permanece independente de hardware.
- **Risco operacional**: o daemon pode gravar configuração de rotação na placa
  quando `screen_rotation` do `config.yml` divergir da placa; o runbook exige
  conferir esse ponto antes de subir o daemon.

### Out of Scope

- EGL/Wayland, incluindo `eglSwapBuffersWithDamageKHR`/EXT (spike separada).
- Qualquer mudança de comportamento dos hooks GL/GLX/Vulkan, do shim ou das
  libs C; firmware e camada antiga (`vulkan_layer/`) intocados.
- Automatizar o acesso à serial/placa: o smoke permanece manual.
- Alterar o `~/.config/Montrics/config.yml` do usuário: o runbook apenas
  verifica as pré-condições; qualquer ajuste é feito pelo usuário.
- Alinhar a documentação editorial divergente: a spec
  `opengl-telemetry-shim` cita `MONTRICS_GL_ENABLE=1` e o `README.md` raiz
  descreve o wrapper antigo (`montrics-gl`) como "prepende o shim" — ambos
  referem-se ao caminho de telemetria GL antigo, não ao wrapper novo
  (`montrics-capture-gl`, `MONTRICS_CAPTURE_GL_ENABLE=1`). Qualquer correção
  desses textos é decisão pendente do usuário (pergunta aberta), não parte
  desta change.
