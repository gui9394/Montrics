# Design

## Context

A camada é uma implicit layer global instalada em duas cópias (host e sandbox do Steam Flatpak), em 32 e 64 bits. Ela só emite telemetria dentro de `vkQueuePresentKHR`, quando uma janela acumula pelo menos 1,0 s de apresentação; carregar a biblioteca ou criar uma instância não gera pacote algum. O loader decide a carga a partir do manifesto: `enable_environment` exige valor exato e `disable_environment` vence quando ambos estão definidos.

"Global" portanto não significa "todo processo emite": só quem cria device e swapchain e chama present emite. A UI do Steam e o CEF não apresentam via Vulkan (observação de campo: Steam aberto com a camada global não gera métricas), então restringir a injeção à árvore do launcher elimina os apresentadores de fora sem perder jogos.

O daemon não tem atribuição de origem: recebe qualquer pacote em `127.0.0.1:9881`, a última chegada sobrescreve a amostra e ela permanece válida por `idle_timeout` de 2,0 s. O firmware quebra a linha do gráfico quando `_status.<monitor>` é `false`, mas o `auto_scale` com `y_min: 0` e sem `y_max` amplifica qualquer ponto isolado.

Ver `proposal.md` - Why para a motivação.

## Goals / Non-Goals

**Goals:**

- Garantir, no nível do loader, que apenas processos com opt-in explícito alimentem o monitor `vulkan_frame`.
- Não emitir janelas cujo frametime derive de ociosidade (sem `fps_out = 0` artificial e sem envenenar o 1% low).
- Manter `service/` e `firmware/` sem alteração; instalação continua scriptada e idempotente.

**Non-Goals:**

- Identificar ou permitir processos individualmente (PID, `comm`, `SteamGameId`, allow/deny list).
- Separar jogo de vídeo/tela cheia dentro da árvore opt-in.
- Garantir métricas para launchers fora do Steam sem configuração manual.
- Alterar escala ou séries do gráfico no firmware.

## Decisions

### 1. Opt-in no manifesto via `enable_environment`

Os dois manifestos (`montrics_telemetry.json` e `montrics_telemetry_32.json`) passam a declarar `enable_environment: {"MONTRICS_LAYER_ENABLE": "1"}` e renomeiam o escape hatch para `disable_environment: {"MONTRICS_LAYER_DISABLE": "1"}`. Sem `MONTRICS_LAYER_ENABLE=1`, o loader não carrega a biblioteca; com as duas variáveis, o disable prevalece (comportamento documentado do loader).

**Nomes:** todas as variáveis usam o namespace `MONTRICS_LAYER_<aspecto>` — `ENABLE`/`DISABLE` para a presença da layer no loader, `DEBUG` e `PORT` para configuração de runtime. `ENABLE` forma um par simétrico com `DISABLE` e descreve o que a variável controla (a layer, cuja única capacidade hoje é telemetria de frames), sem prometer o produto inteiro. O loader exige o valor exato `1` no enable, mas o disable reage a qualquer valor não vazio; o README deve documentar essa assimetria.

- **Por quê:** garantia no ponto de carga, custo zero fora do escopo e nenhuma atribuição no daemon.
- **Alternativas descartadas:** (a) manter opt-out e negar processos por lista — exige PID no payload e manutenção de lista; (b) detectar foco/fullscreen via compositor — sem API portátil em GNOME/Wayland; (c) gate interno em `SteamGameId` — viável, mas o repasse de marcadores para nativo/Proton/shortcut não está validado e adiciona código C; (d) nomear o opt-in como `MONTRICS_LAYER_FRAME` — mais específico, mas quebra o par simétrico ENABLE/DISABLE e fica impreciso quando a layer ganhar outras métricas.
- O escape hatch por jogo (`MONTRICS_LAYER_DISABLE=1`) continua funcionando por causa da precedência do disable.

### 2. Injeção no launcher, não por jogo

No Steam Flatpak, a configuração recomendada é `flatpak override --user --env=MONTRICS_LAYER_ENABLE=1 com.valvesoftware.Steam`. O override de app persiste a atualizações, cobre o autostart de sessão e é herdado pelos jogos lançados pelo cliente. Evidência de que a herança não é bloqueada: `steam.sh` só mexe em `LD_PRELOAD`/`LD_LIBRARY_PATH`/`STEAM_RUNTIME`, `steamwebhelper.sh` apenas acrescenta variáveis e o pressure-vessel transporta o ambiente (mesmo caminho de `PROTON_*` e `MANGOHUD`).

- **Por quê:** uma configuração única cobre Steam, Proton e shortcuts não-Steam lançados pelo Steam, sem atrito por jogo.
- **Alternativas descartadas:** editar o `.desktop` exportado do Flatpak (regenerado) ou `steam.sh` (sobrescrito por atualização); `environment.d` (global, contaminaria host apps); `MONTRICS_LAYER_ENABLE=1 steam` (vale só para aquela sessão).
- Para Steam nativo: cópia do `.desktop` em `~/.local/share/applications/` com `Exec=env MONTRICS_LAYER_ENABLE=1 ...` ou wrapper. Para jogos fora do Steam: `MONTRICS_LAYER_ENABLE=1` no wrapper/launch options.
- Exige reiniciar o Steam: a variável é lida no início dos processos.

### 3. Descarte de janelas abertas por descontinuidade

Constante fixa `IDLE_GAP_RESET_MS = 250` (piso de ~4 fps). Em `vkQueuePresentKHR`, se existir `last_out_instant` e o delta até o present atual exceder o limiar, a janela corrente é descartada e reiniciada (`window_start_time = now`, contadores e amostras zerados) sem emitir pacote; o present atual passa a ser o primeiro da nova janela. Em `record_app_frame`, o mesmo delta acima do limiar não entra em `app_ft_samples` e não atualiza `current_ft_app`.

- **Por quê:** o delta do gap deixa de virar frametime e a janela deixa de dividir frames pelo tempo ocioso; o 1% low não recebe a amostra do gap.
- **Limiar:** 250 ms preserva apresentadores legítimos a partir de 5 fps e descarta ociosidade de alt-tab/pause, que é ordens de grandeza maior. Alternativas: 500 ms (ainda permitiria janela de ~2 fps), 1 s (permitiria janela de 1 fps com `fps_out = 0`), valor configurável (superfície sem necessidade).
- **Custo:** um hitch de 400 ms em jogo reinicia a janela e perde até 1 s de amostras; é preferível a emitir um ponto falso de 0 fps que distorce o gráfico por 30 pontos.

### 4. Instalação única, manifesto como fonte de verdade

`install.sh` continua responsável por compilar e copiar os dois manifestos e as duas `.so` para `~/.local/share/vulkan/implicit_layer.d/` e para `~/.var/app/com.valvesoftware.Steam/.local/share/vulkan/implicit_layer.d/`. Nenhuma flag nova.

- **Por quê:** evita duas fontes de verdade e mantém o fluxo atual (`make vulkan-layer-install`).
- **Alternativa descartada:** gerar o manifesto no install conforme um modo opt-in/opt-out — mais complexidade sem ganho.

### 5. Nenhuma mudança no daemon

Com a camada opt-in, a ausência de jogo produz zero pacotes; o `ComponentMonitor` já reporta indisponibilidade, publica o payload canônico zerado e o firmware já usa `POINT_NONE` para quebrar a série. O comportamento é registrado como contrato na delta de `telemetry-collection`.

- **Por quê:** o problema é de origem, não de processamento; filtrar no daemon exigiria identidade de processo e uma lista.
- **Alternativa descartada:** allow/deny list no daemon — fora de escopo por decisão do usuário.

## Risks / Trade-offs

- [Manifesto novo instalado, mas launcher sem `MONTRICS_LAYER_ENABLE=1`] → nenhuma métrica de jogo. Mitigação: passo de migração explícito no README e teste de aceitação após instalar.
- [Jogos lançados fora do Steam deixam de emitir] → documentar `MONTRICS_LAYER_ENABLE=1` no wrapper/launch options de Heroic/Lutris/CLI.
- [CEF/Steam UI adotar Vulkan no futuro] → voltam pacotes residuais. Risco aceito; detectável pelo teste de aceitação (Steam aberto sem jogo deve ficar em gap) e mitigável depois com gate por marcador.
- [Limiar de 250 ms agressivo para taxa muito baixa] → piso documentado de ~4 fps; reavaliar a constante se aparecer caso real.
- [Duas cópias do manifesto divergirem] → `install.sh` copia ambas; README lista os dois caminhos.
- [Escape hatch renomeado] → `DISABLE_VK_LAYER_MONTRICS` deixa de funcionar na camada nova. Mitigação: README e migração indicam `MONTRICS_LAYER_DISABLE=1`.
- [Override não aplicado ao Steam já em execução] → reiniciar o cliente; documentado.

## Migration Plan

1. Compilar e instalar: `make vulkan-layer-install` (ou `./vulkan_layer/install.sh`); o manifesto novo renomeia o escape hatch para `MONTRICS_LAYER_DISABLE`.
2. Configurar o launcher: `flatpak override --user --env=MONTRICS_LAYER_ENABLE=1 com.valvesoftware.Steam` e reiniciar o Steam.
3. Verificar: Steam aberto sem jogo → gráfico em gap e `_status.frame = false`; jogo aberto → métricas; alt-tab/pause → sem ponto de 0 fps.
4. Rollback: `flatpak override --user --unset-env=MONTRICS_LAYER_ENABLE com.valvesoftware.Steam` e reinstalar o manifesto opt-out anterior.
