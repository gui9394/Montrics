# daemon-frame-capture

Camada nativa de captura de quadros para o daemon Montrics: intercepta trocas
de buffer OpenGL (GLX/EGL) e presents Vulkan e emite um evento por quadro
apresentado, sem overlay, sem HUD e sem cálculo de métricas. O cálculo de FPS,
frametime e 1% low vive no daemon.

Esta camada coexiste com `vulkan_layer/` (a camada antiga), sem sobrescrever
seus arquivos nem reutilizar suas variáveis de ativação. As duas camadas nunca
devem ficar ativas ao mesmo tempo no mesmo processo; se os dois monitores
forem configurados no daemon, as portas precisam ser distintas.

## Contrato do datagrama

Um datagrama UDP por quadro apresentado, enviado para `127.0.0.1` na porta
configurada (padrão `9881`). Não há batching: cada troca de buffer ou present
interceptado gera exatamente um datagrama, enviado de forma não-bloqueante e
best-effort (erro de envio é descartado, sem retry e sem escrita em arquivo no
caminho de apresentação).

O corpo do datagrama é uma única linha JSON, sem espaços, contendo exatamente
três chaves inteiras:

```json
{"pid":<int>,"seq":<int>,"t_ns":<int>}
```

Exemplo: `{"pid":1234,"seq":42,"t_ns":123456789}`

- `pid` — inteiro com o PID do processo emissor, obtido de `getpid()`
  (cacheado na primeira emissão).
- `seq` — inteiro não negativo que cresce em 1 por quadro no processo,
  a partir de um contador atômico por processo (`uint64_t`). Serve para o
  daemon detectar perda de datagramas e quadros fora de ordem.
- `t_ns` — inteiro em nanossegundos de `CLOCK_MONOTONIC`, lido no momento da
  troca/present.

Não há identificador de API nem métricas agregadas no payload: um quadro
apresentado por Vulkan e outro por OpenGL têm o mesmo conjunto de chaves.
Como só há inteiros, o payload não depende de separador decimal de locale.

## Variáveis de ambiente

Variáveis próprias desta camada (nenhuma reutiliza os nomes da camada antiga):

| Variável | Efeito |
| --- | --- |
| `MONTRICS_CAPTURE_ENABLE` | Ativa a layer Vulkan (`=1` no `enable_environment` do manifesto). |
| `MONTRICS_CAPTURE_DISABLE` | Inibe a layer Vulkan (`=1` no `disable_environment` do manifesto); prevalece sobre `MONTRICS_CAPTURE_ENABLE`. |
| `MONTRICS_CAPTURE_GL_ENABLE` | Ativa o shim OpenGL; o wrapper `montrics-capture-gl` a define e faz `LD_PRELOAD` do shim. |
| `MONTRICS_CAPTURE_GL_DISABLE` | Inibe o shim OpenGL; prevalece sobre `MONTRICS_CAPTURE_GL_ENABLE`. |
| `MONTRICS_CAPTURE_PORT` | Porta UDP de destino em `127.0.0.1`. Padrão `9881`; ausente, vazia ou inválida mantém `9881`. |

Sem a variável de ativação da respectiva camada, a camada permanece inerte:
nenhum datagrama é enviado e o processo apresenta quadros normalmente.

## Diretórios de instalação próprios

Instalação local (sem nível de sistema), em diretórios que não colidem com
`vulkan_layer/`:

- Manifestos da layer Vulkan implícita:
  `~/.local/share/vulkan/implicit_layer.d/montrics_capture.json` (64 bits) e
  `~/.local/share/vulkan/implicit_layer.d/montrics_capture_32.json` (32 bits).
- Bibliotecas:
  `~/.local/lib/montrics-capture/lib/x86_64-linux-gnu/` (64 bits) e
  `~/.local/lib/montrics-capture/lib/i386-linux-gnu/` (32 bits), contendo
  `libmontrics_capture_shim.so`, `libmontrics_capture_gl.so` e
  `libmontrics_capture_vk.so` (com sufixo `_32` na variante de 32 bits).
- Wrapper OpenGL: `~/.local/bin/montrics-capture-gl`.

O `install.sh` é somente do host: ele lê os artefatos do diretório de build
e instala apenas nesses destinos, sem ler, criar, alterar nem remover
arquivos sob o prefixo do Steam Flatpak
(`~/.var/app/com.valvesoftware.Steam`). Para uso no Steam Flatpak, use a
extensão da seção seguinte — não copie arquivos para o prefixo do app.

O manifesto `VK_LAYER_MONTRICS_capture` declara `functions` apontando
`vkNegotiateLoaderLayerInterfaceVersion`, `enable_environment`
`MONTRICS_CAPTURE_ENABLE=1` e `disable_environment`
`MONTRICS_CAPTURE_DISABLE=1`. Nenhum caminho de `vulkan_layer/` é tocado.

## Extensão Flatpak para o Steam Flatpak

A camada também é empacotada como a extensão de runtime Flatpak
`org.freedesktop.Platform.VulkanLayer.MontricsCapture` (ramo `26.08`, prefixo
`/usr/lib/extensions/vulkan/MontricsCapture`), consumível pelo Steam Flatpak
sem escrever nada no prefixo do app. A ativação é somente por launch option
do jogo (seção abaixo); a instalação nativa do host, descrita acima, continua
independente.

Todos os artefatos de build ficam em `daemon-frame-capture/build/`
(inclusive o build e o repositório local da extensão em
`daemon-frame-capture/build/flatpak/`); nenhum artefato gerado fica na raiz
de `daemon-frame-capture/`.

Build e instalação, a partir da raiz do repositório:

```sh
make frame-capture-flatpak-build
flatpak remote-add --user --no-enumerate --no-gpg-verify montrics-local "file://$PWD/daemon-frame-capture/build/flatpak/repo"
flatpak install --user montrics-local org.freedesktop.Platform.VulkanLayer.MontricsCapture//26.08
```

(`make frame-capture-flatpak-build` roda `flatpak-builder` no host, fora do
agregado `build`; na primeira execução ele baixa as extensões do SDK i386 do
Flathub.) Para atualizar a extensão depois de uma mudança no código, repita
o build e o `flatpak install --user`. Para remover a extensão:

```sh
flatpak uninstall --user org.freedesktop.Platform.VulkanLayer.MontricsCapture//26.08
```

### Launch options no Steam Flatpak

Em Propriedades do jogo → Opções de inicialização, conforme a API do jogo:

- Vulkan: `MONTRICS_CAPTURE_ENABLE=1 %command%`
- OpenGL: `/usr/lib/extensions/vulkan/MontricsCapture/bin/montrics-capture-gl %command%`

O wrapper OpenGL precisa do caminho absoluto porque o `PATH` do Steam não
inclui o `bin/` da extensão — escrever apenas
`montrics-capture-gl %command%` não encontra o executável.

### Remoção manual de resíduos antigos no prefixo do Steam

Instalações antigas copiavam arquivos para dentro do prefixo do Steam
Flatpak. O `install.sh` atual não faz mais isso nem limpa esses resíduos:
remova-os manualmente, se existirem, sob
`~/.var/app/com.valvesoftware.Steam/.local/`:

- Em `share/vulkan/implicit_layer.d/`: `montrics_capture*.json`,
  `montrics_telemetry*`, `pcmon_*`, `libVkLayer_pcmon*` e
  `libVkLayer_montrics*`.
- Em `bin/`: `montrics-capture-gl` e `montrics-gl`.
- Em `lib/`: os diretórios `montrics-capture/` e `montrics/`.

Faça a remoção antes de ativar a extensão: manifestos antigos com o mesmo
nome de layer (`VK_LAYER_MONTRICS_capture`) podem colidir com os da extensão.

**Nunca remova `steamoverlay_*` nem `steamfossilize_*`**: são arquivos do
próprio Steam (overlay e cache de shaders), não da Montrics, e devem
permanecer intactos mesmo quando estiverem no mesmo diretório dos resíduos
acima.

## Proveniência

O código copiado vem do MangoHud stable:

- Tag: `v0.8.4`
- Commit: `992103e4fb744897826de04ea00a2f71e7018214`
- Fonte de referência: checkout local do MangoHud stable
  (`/var/home/paulo/montrics-spike/src/MangoHud-stable` durante o desenvolvimento)

Os arquivos foram copiados e reduzidos para conter apenas o caminho de
captura: sem ImGui, overlay/HUD, spdlog, `config`, `blacklist`, `fps_limiter`,
`control`, `keybinds`, stats de hardware, dbus ou wayland. Os avisos de
licença originais são preservados nos arquivos copiados, com nota explícita
das alterações; os textos completos estão em
[`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).

## Arquivos copiados

Arquivos copiados do MangoHud stable `v0.8.4`
(commit `992103e4fb744897826de04ea00a2f71e7018214`) para `daemon-frame-capture/`,
com a redução e as adaptações descritas:

| Origem no MangoHud stable | Destino | Alteração |
| --- | --- | --- |
| `include/elfhacks.h` | `include/elfhacks.h` | Cópia com aviso zlib-style preservado. |
| `src/elfhacks.c` | `src/elfhacks.c` | Cópia com aviso zlib-style preservado. |
| `src/real_dlsym.c`, `src/real_dlsym.h` | `src/real_dlsym.c`, `src/real_dlsym.h` | Suporte ao shim; avisos preservados. |
| `src/gl/shim.c` | `src/gl/shim.c` | Nome da biblioteca adjacente carregada trocado de `libMangoHud_opengl.so` para `libmontrics_capture_gl.so`; nota de alteração no arquivo. Alteração Montrics sobre o `v0.8.4`: os entry points de damage `eglSwapBuffersWithDamageKHR` e `eglSwapBuffersWithDamageEXT` foram adicionados com `CREATE_FWD` (encaminhamento para a biblioteca adjacente, como os demais EGL) e registrados na tabela `hooks[]` junto dos demais `ADD_HOOK(egl...)`. |
| `src/gl/inject_glx.cpp` | `src/gl/inject_glx.cpp` | Reduzido: hooks GLX mantidos, cada troca chama `montrics_capture_emit()` uma vez; removidos ImGui, spdlog, `gl_hud`, `gl_renderer`, `config`, `blacklist` e `fps_limiter`. |
| `src/gl/inject_egl.cpp` | `src/gl/inject_egl.cpp` | Reduzido: hooks EGL mantidos, `eglSwapBuffers` chama `montrics_capture_emit()` uma vez; removidos ImGui, spdlog, `gl_hud`, `config`, `blacklist` e `fps_limiter`. Alterações Montrics sobre o `v0.8.4`: hooks de damage `eglSwapBuffersWithDamageKHR` e `eglSwapBuffersWithDamageEXT` adicionados no mesmo estilo (resolução lazy por `get_egl_proc_address()`, `montrics_capture_emit()` uma vez quando o opt-in está ativo e encaminhamento dos argumentos inalterados), com os dois nomes incluídos no `name_to_funcptr_map` para que `eglGetProcAddress` devolva o hook; e null guards em todos os hooks EGL — quando a função real não resolve, o hook retorna o valor de falha do entry point (`EGL_FALSE` para booleanos, `EGL_NO_DISPLAY` para handles) sem emitir datagrama e sem derrubar o processo hospedeiro. |
| `src/loaders/loader_glx.h`, `src/loaders/loader_glx.cpp` | `src/loaders/loader_glx.h`, `src/loaders/loader_glx.cpp` | Loaders mínimos dos resolvedores GLX usados pelos hooks. |
| `src/loaders/loader_x11.h`, `src/loaders/loader_x11.cpp` | `src/loaders/loader_x11.h`, `src/loaders/loader_x11.cpp` | Loaders mínimos usados pelos hooks GLX. |
| `src/gl/gl.h` | `src/gl/gl.h` | Apenas as declarações dos entry points hookados (GLX e EGL), sem `gl_hud` nem `gl_renderer`; `glad` não foi copiado porque o código reduzido não usa símbolos `glad_*`. Alteração Montrics sobre o `v0.8.4`: declarações de `eglSwapBuffersWithDamageKHR` (`EGLint *rects` não-const) e `eglSwapBuffersWithDamageEXT` (`const EGLint *rects`) adicionadas junto da declaração EGL existente, dentro do bloco `extern "C"`, com a nota de alterações do cabeçalho estendida. |
| `src/vulkan.cpp` | `src/vk_layer.cpp` | Reduzido ao plumbing da layer e ao hook de `vkQueuePresentKHR`, que chama `montrics_capture_emit()` uma vez e repassa o present; sem overlay, acquire, stats, `control`, `keybinds`, `config` e `blacklist`. |
| `src/mangohud.json.in` | `montrics_capture.json`, `montrics_capture_32.json` | Manifesto adaptado: nome `VK_LAYER_MONTRICS_capture`, `library_path` relativo ao próprio manifesto e variáveis próprias de ativação/desativação. |

O restante de `daemon-frame-capture/` é código próprio desta camada (emissor
`capture_emit`, tabela de dispatch Vulkan mínima, `Makefile`, `install.sh`,
wrapper `montrics-capture-gl` e ferramenta de captura em Python), não copiado
do MangoHud.

## Validação EGL/Wayland sem jogo

Validação reproduzível dos hooks EGL com damage em sessão Wayland ativa, sem
depender de nenhum jogo instalado: o cliente mínimo
`tools/egl_damage_harness.c` conecta ao display Wayland, resolve os entry
points por `eglGetProcAddress` (caminho interposto pela camada quando o shim
está pré-carregado) e chama cada variante de damage swap 32 vezes com um
retângulo. A camada precisa estar construída (`make -C daemon-frame-capture 64`
produz `libmontrics_capture_shim.so`).

(a) Construir o harness:

```sh
make -C daemon-frame-capture egl_damage_harness
```

(b) Em segundo plano, capturar os datagramas em `127.0.0.1:9881`:

```sh
python3 daemon-frame-capture/tools/capture_frames.py --port 9881 --seconds 15 --out /tmp/dfc-egl-damage.jsonl &
```

(c) Com a camada ativa, rodar o harness:

```sh
MONTRICS_CAPTURE_GL_ENABLE=1 LD_PRELOAD=daemon-frame-capture/build/libmontrics_capture_shim.so daemon-frame-capture/build/egl_damage_harness
```

Expectativa: o harness imprime `KHR ok=32/32 EXT ok=32/32`
(32 chamadas de `eglSwapBuffersWithDamageKHR` + 32 de
`eglSwapBuffersWithDamageEXT`) e saí com código 0; o arquivo JSONL recebe
exatamente 64 datagramas `{"pid":...,"seq":...,"t_ns":...}` do PID do harness,
com `seq` contínuo de 1 a 64 (contar com `wc -l /tmp/dfc-egl-damage.jsonl`).

(d) Sem emissão: repetir a mesma execução com o opt-in inibido,

```sh
MONTRICS_CAPTURE_GL_DISABLE=1 LD_PRELOAD=daemon-frame-capture/build/libmontrics_capture_shim.so daemon-frame-capture/build/egl_damage_harness
```

e também sem `LD_PRELOAD` (funções reais direto, sem interposição):

```sh
daemon-frame-capture/build/egl_damage_harness
```

Expectativa em ambas as execuções: 0 datagramas novos no JSONL.

(e) Sanidade ponta a ponta com aplicativo real, sob o mesmo `LD_PRELOAD`:

```sh
MONTRICS_CAPTURE_GL_ENABLE=1 LD_PRELOAD=daemon-frame-capture/build/libmontrics_capture_shim.so es2gears_wayland
```

Expectativa: `es2gears_wayland` apresenta quadros normalmente (usa
`eglSwapBuffers` simples) e cada quadro interceptado gera um datagrama no
JSONL enquanto a captura de (b) estiver escutando.

## Licenças

Ver [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md) para os avisos MIT
(MangoHud) e zlib-style (`elfhacks`).
