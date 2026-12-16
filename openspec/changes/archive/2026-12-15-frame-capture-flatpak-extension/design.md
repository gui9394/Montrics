# Design

## Context

Ver `proposal.md` — Why. Estado e restrições que moldam a abordagem:

- **Build atual**: `daemon-frame-capture/Makefile` grava `capture_emit.o`,
  `real_dlsym.o`, `elfhacks.o` (e variantes `_32`), os seis `.so` e o
  `egl_damage_harness` na raiz de `daemon-frame-capture/`; `clean` apaga
  arquivos por nome. O `install.sh` copia esses artefatos da raiz para
  `~/.local/...` e, quando existe, replica tudo sob
  `~/.var/app/com.valvesoftware.Steam`.
- **Ponto de extensão do runtime**: o Steam Flatpak usa
  `org.freedesktop.Platform/x86_64/26.08`; o ponto de extensão é
  `org.freedesktop.Platform.VulkanLayer` (`directory=lib/extensions/vulkan`,
  `subdirectories=true`, `merge-dirs=share/vulkan/implicit_layer.d;...`), e o
  `XDG_DATA_DIRS` do sandbox inclui `/usr/lib/extensions/vulkan/share`. A
  extensão `org.freedesktop.Platform.VulkanLayer.MangoHud//26.08` (instalada no
  host) é o precedente de layout: prefixo
  `/usr/lib/extensions/vulkan/MangoHud`, libs nas duas arquiteturas, wrapper em
  `bin/` e manifestos com `library_path` absoluto.
- **Fatos verificados no host** (2026-12-15):
  - `flatpak run --command=flatpak-builder org.flatpak.Builder --version` →
    `flatpak-builder-1.4.12`; não há `flatpak-builder` no sistema.
  - `flatpak run --command=flatpak-builder org.flatpak.Builder --show-manifest
    <manifest>` imprime o manifest resolvido em JSON em segundos, mas **exige
    caminho absoluto**: o sandbox do app não enxerga `/tmp` do host nem caminhos
    relativos ao cwd do shell (o repositório em `$HOME` é visível pelo
    `filesystems=host` do app). O mesmo vale para `--repo`, `--state-dir` e o
    diretório de build.
  - `org.freedesktop.Platform//26.08` e `org.freedesktop.Sdk//26.08` estão
    instalados; `org.freedesktop.Sdk.Compat.i386//26.08` e
    `org.freedesktop.Sdk.Extension.toolchain-i386//26.08` existem no Flathub
    (`flatpak remote-info --system flathub <ref>`) mas **não** estão instalados
    (só a 25.08 do Compat) — a primeira build da extensão baixa as duas.
  - No runtime 26.08 (glibc 2.44) `$LIB` expande para `lib/x86_64-linux-gnu`:
    `LD_DEBUG=libs LD_PRELOAD='/$LIB/libm.so.6' /usr/bin/true` carrega
    `/lib/x86_64-linux-gnu/libm.so.6`, enquanto `LD_PRELOAD='$LIB/libm.so.6'`
    (sem `/` inicial) e `/usr/lib/$LIB/...` falham. Ou seja: o wrapper da
    extensão precisa de **caminho absoluto** com `$LIB` logo após o prefixo.
- **Restrições**: Linux; a camada não ganha dependência de runtime; o build
  nativo (64/32/harness) tem de continuar funcionando no host; nada de tocar em
  `vulkan_layer/`; nada de escrita no prefixo do Steam, nem para limpeza.

## Goals / Non-Goals

**Goals:**

- Camada empacotada como extensão de runtime Flatpak consumível pelo Steam
  Flatpak, sem escrever nada no prefixo do app.
- Nenhum artefato de build na árvore versionada: tudo em
  `daemon-frame-capture/build/`, ignorado pelo git.
- Um único lugar define o layout da extensão (alvo `install-extension` do
  Makefile), reutilizado pelo manifest e testável no host sem sandbox.
- Build da extensão reproduzível por `flatpak-builder` a partir de um manifest
  versionado, pronto para ser consumido por automação futura.

**Non-Goals:**

- Publicar no Flathub, escrever workflow de CI ou assinar o repositório local.
- Limpar automaticamente resíduos do prefixo do Steam (fica documentado).
- Alterar o contrato do datagrama, os hooks, o shim ou os manifestos do host.
- Criar `metainfo.xml` ou declarar licença própria do projeto.
- Suportar runtimes diferentes de `26.08` ou arquiteturas além de x86_64/i386.

## Decisions

### D1 — Extensão de runtime, não app

`id: org.freedesktop.Platform.VulkanLayer.MontricsCapture`,
`runtime: org.freedesktop.Platform`, `runtime-version: '26.08'`,
`sdk: org.freedesktop.Sdk`, `build-extension: true`,
`separate-locales: false`, `appstream-compose: false`,
`build-options.prefix: /usr/lib/extensions/vulkan/MontricsCapture`.

**Alternativa rejeitada:** empacotar como app Flatpak ou copiar arquivos para o
prefixo do Steam. O prefixo do app é recriado/atualizado pelo Flatpak e não é o
ponto de extensão do runtime; só `lib/extensions/vulkan` é montado no sandbox e
mesclado no `XDG_DATA_DIRS`. Sem `metainfo.xml` porque o repositório não
declara licença própria — inventar uma licença seria pior que omitir.

### D2 — Manifest versionado com fonte `type: dir`, sem depender de `skip`

O manifest fica em
`daemon-frame-capture/flatpak/org.freedesktop.Platform.VulkanLayer.MontricsCapture.yml`
e o módulo usa `buildsystem: simple` com uma única fonte
`- type: dir, path: ..` (a pasta `daemon-frame-capture/`). O primeiro
`build-command` remove qualquer `build/` copiado do host (`rm -rf build`), de
modo que artefatos velhos do build nativo nunca entrem na extensão.

**Alternativa rejeitada:** `skip: [build]` na fonte `dir` — não foi verificado
nesta versão do `flatpak-builder` e, se ignorado silenciosamente, reintroduziria
artefatos velhos; e listar arquivos individualmente, que quebra a cada arquivo
novo em `src/`.

### D3 — 32 bits no SDK por toolchain i386, com o Makefile parametrizado

`sdk-extensions` declara `org.freedesktop.Sdk.Compat.i386` e
`org.freedesktop.Sdk.Extension.toolchain-i386`. O Makefile passa a expor, todos
com `?=`: `CC32` (padrão `$(CC)`), `CXX32` (padrão `$(CXX)`), `ARCH32_FLAGS`
(padrão `-m32 -nostartfiles -L/usr/lib/i386-linux-gnu`) e o flag usado no probe
de `crtbeginS.o`/`crtendS.o` (`ARCH32_MFLAG`, padrão `-m32`), com o probe
usando `$(CC32)`. No manifest, o build de 32 bits roda com
`CC32=i686-unknown-linux-gnu-gcc CXX32=i686-unknown-linux-gnu-g++`,
`ARCH32_MFLAG=` vazio e `ARCH32_FLAGS=-nostartfiles`, depois de habilitar a
toolchain do SDK (`/usr/lib/sdk/toolchain-i386/enable.sh`, quando existir — a
convenção do SDK é montada em `/usr/lib/sdk/<extensão>`); o `-nostartfiles`
com `crtbeginS.o`/`crtendS.o` explícitos continua valendo pelo mesmo motivo do
build nativo (inicializadores estáticos de C++ sem `__dso_handle`).

**Alternativa rejeitada:** `-m32` com o gcc nativo dentro do SDK — o SDK não
traz multilib; e manter os flags do host fixos no Makefile, que quebraria o
build no sandbox sem tocar no build nativo.

### D4 — Layout instalado por `make install-extension`, não por `cp` no manifest

O Makefile ganha o alvo `install-extension` com `EXT_DEST ?= $(BUILD_DIR)/extension`
que monta: `$(EXT_DEST)/lib/x86_64-linux-gnu/libmontrics_capture_{shim,gl,vk}.so`
(a partir dos artefatos de 64 bits), `$(EXT_DEST)/lib/i386-linux-gnu/` com os
mesmos nomes (a partir dos artefatos `_32`, sem o sufixo),
`$(EXT_DEST)/bin/montrics-capture-gl` (a partir de
`flatpak/montrics-capture-gl-extension`, modo 0755) e
`$(EXT_DEST)/share/vulkan/implicit_layer.d/montrics_capture_extension{,_32}.json`.
O alvo falha se um artefato esperado estiver ausente. O manifest só chama
`make install-extension EXT_DEST="$FLATPAK_DEST"`.

**Alternativa rejeitada:** `cp`/`install` em `build-commands` — duplicaria a
regra de nomes (sufixo `_32`) em dois lugares e não seria testável no host sem
sandbox.

### D5 — `BUILD_DIR ?= build`, `clean` remove o diretório

Todos os objetos, `.so` e o harness passam a ser gerados em `$(BUILD_DIR)`
(criado pelo próprio build), `clean` faz `rm -rf $(BUILD_DIR)` e os artefatos
soltos que hoje existem na raiz de `daemon-frame-capture/` (untracked, gerados)
são removidos de vez. `build/` é gerado e ignorado pelo git: nada de `.gitkeep`
nem de pasta vazia versionada.

**Premissa registrada:** o pedido de "uma pasta de build versionada" foi lido
como *definições de build versionadas* (Makefile, manifest, manifestos Vulkan e
wrapper da extensão) com *saídas geradas e ignoradas* — commitar binários ou um
repositório Flatpak contradiz o próprio pedido de não deixar artefatos de build
junto do código-fonte.

### D6 — `install.sh` só no host

O script passa a ler os artefatos de `$(BUILD_DIR)` (padrão `build`, sobrescrevível
por `BUILD_DIR` no ambiente), mantém `--build-only`/`--install-only` e instala
apenas em `~/.local/share/vulkan/implicit_layer.d/`,
`~/.local/lib/montrics-capture/lib/{x86_64-linux-gnu,i386-linux-gnu}/` e
`~/.local/bin/`. Toda a lógica do prefixo do Steam sai do script — sem leitura,
escrita ou remoção, nem para limpar.

**Alternativa rejeitada:** manter a cópia no prefixo do Steam "por
compatibilidade" — é justamente o caminho que o sandbox não expõe ao loader, e
manter dois mecanismos de ativação convida a manifests duplicados.

### D7 — Alvos no `Makefile` raiz

- `frame-capture-build`: `$(call run_cmd,make -C daemon-frame-capture clean all 32)`,
  espelhando `vulkan-layer-build`; entra no agregado `build`.
- `frame-capture-clean`: `$(MAKE) -C daemon-frame-capture clean`; entra no
  agregado `clean`.
- `frame-capture-flatpak-build`: roda **no host**, fora do agregado `build`, com
  `FLATPAK_BUILDER ?= flatpak run --command=flatpak-builder org.flatpak.Builder`,
  `FLATPAK_BUILDER_FLAGS ?=`, diretórios **absolutos** sob
  `$(CURDIR)/daemon-frame-capture/build/flatpak/{app,state,repo}`, manifest em
  `$(CURDIR)/daemon-frame-capture/flatpak/…yml`, `--force-clean`, `--user` e
  `--install-deps-from=flathub`.

**Alternativa rejeitada:** colocar o build da extensão dentro do agregado
`build` (exigiria `org.flatpak.Builder` e rede em todo `make build`) ou rodá-lo
pelo `run_cmd` do DevContainer (o `flatpak-builder` é ferramenta do host).

### D8 — Manifestos e wrapper próprios da extensão

`daemon-frame-capture/flatpak/montrics_capture_extension.json` e
`montrics_capture_extension_32.json` repetem `name`, `api_version`, `functions`,
`enable_environment` e `disable_environment` dos manifestos do host e trocam o
`library_path` relativo por
`/usr/lib/extensions/vulkan/MontricsCapture/lib/{x86_64,i386}-linux-gnu/libmontrics_capture_vk.so`.
`daemon-frame-capture/flatpak/montrics-capture-gl-extension` repete a composição
de `LD_PRELOAD` do wrapper do host (append ao final, sem duplicar, token `$LIB`
literal, `MONTRICS_CAPTURE_GL_ENABLE=1`, `exec "$@"`) com o caminho absoluto da
extensão. Os arquivos do host ficam intactos.

**Alternativa rejeitada:** gerar os manifestos da extensão a partir dos do host
no build — o manifesto instalado precisa ser um arquivo inspecionável e
versionado, e a geração esconderia a diferença de `library_path`.

### D9 — Verificação em duas camadas

Checks automáticos de segundos: `--show-manifest` do manifest (parse JSON e
asserção de `id`, `build-extension`, `prefix`, `sdk-extensions` e fonte `dir`),
parse dos dois manifestos Vulkan, `sh -n` do wrapper, `bash -n` do
`install.sh` com ausência de qualquer referência a `com.valvesoftware.Steam`,
build nativo 64/32 em `build/` com `file` nos artefatos, `install-extension` em
`EXT_DEST` temporário conferindo o layout e `git check-ignore` do diretório de
build. O build real da extensão e o aceite no Steam Flatpak ficam como tarefa
manual, com pós-condição rápida sobre o diretório exportado.

## Risks / Trade-offs

- **Extensões i386 do SDK ausentes no host** (só a 25.08 do Compat está
  instalada) → a primeira build baixa `Sdk.Compat.i386//26.08` e
  `Sdk.Extension.toolchain-i386//26.08` do Flathub (`--user
  --install-deps-from=flathub`); se a rede falhar, registrar bloqueio em vez de
  reduzir o escopo.
- **`$LIB` só expande em entrada absoluta** → o wrapper da extensão usa caminho
  absoluto (verificado no runtime 26.08); o wrapper do host, que usa
  `$HOME/.local/...`, continua válido.
- **Manifestos implícitos duplicados** (resíduos do prefixo do Steam com o mesmo
  `name` de layer da extensão) → o `install.sh` deixa de escrever lá e a
  documentação lista a remoção manual; se o loader acusar duplicidade no
  aceite, parar e reportar em vez de renomear a layer silenciosamente.
- **Fonte `dir` copiando `build/` do host** → primeiro `build-command` faz
  `rm -rf build` dentro do sandbox (D2).
- **FUSE ausente no sandbox do Builder** → `FLATPAK_BUILDER_FLAGS` permite
  acrescentar `--disable-rofiles-fuse` sem editar o alvo.
- **Build da extensão lento e dependente de rede** → fora do agregado `build`;
  os checks automáticos não disparam build real.
- **32 bits no SDK difere do host** (`-m32`, `-L/usr/lib/i386-linux-gnu`) → D3
  parametriza tudo por variáveis `?=`, sem duplicar regras.

## Migration Plan

1. `make -C daemon-frame-capture clean` + remoção dos artefatos soltos na raiz;
   a partir daí todo build nativo escreve em `daemon-frame-capture/build/`.
2. `install.sh` deixa de replicar no prefixo do Steam; quem usava essa cópia
   passa a usar a extensão (launch options documentadas no README).
3. `make frame-capture-flatpak-build` gera o repositório local em
   `daemon-frame-capture/build/flatpak/repo`; a instalação é
   `flatpak remote-add --user --no-enumerate` + `flatpak install --user` do ref
   da extensão no ramo `26.08` (documentado no README).
4. Resíduos antigos do prefixo do Steam são removidos manualmente conforme a
   lista do README, preservando `steamoverlay_*` e `steamfossilize_*`.
5. **Rollback:** `flatpak uninstall --user
   org.freedesktop.Platform.VulkanLayer.MontricsCapture//26.08` remove a
   extensão; `make -C daemon-frame-capture clean` remove o diretório de build;
   a instalação nativa no host continua independente e não é afetada.

## Open Questions

- Se o aceite no Steam Flatpak acusar colisão de layer com resíduos do prefixo
  do Steam, decidir entre exigir a limpeza manual (caminho padrão) ou dar à
  extensão um `name` de layer distinto — não muda os requisitos enquanto o
  prefixo estiver limpo.
- Automação (GitHub Actions) e publicação no Flathub ficam fora de escopo; o
  manifest com `type: dir` e o layout por `make install-extension` são o
  insumo que essa automação consumirá.
