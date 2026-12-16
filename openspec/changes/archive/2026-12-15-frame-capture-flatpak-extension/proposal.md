# Proposal

## Why

A camada `daemon-frame-capture` só existe hoje como instalação nativa no host:
o `install.sh` ainda replica os artefatos para dentro do prefixo do Steam
Flatpak (`~/.var/app/com.valvesoftware.Steam`), um caminho que não é o ponto de
extensão que o runtime oferece ao loader Vulkan/GL do jogo, e o `Makefile` deixa
objetos, bibliotecas e o harness soltos na raiz do código-fonte. Precisamos
empacotar a camada como extensão de runtime Flatpak — o mesmo mecanismo que o
Steam Flatpak já usa para `MangoHud` e `gamescope` — e mover todo artefato de
build para uma pasta `build/` fora da árvore versionada.

## What Changes

- Novo manifest versionado
  `daemon-frame-capture/flatpak/org.freedesktop.Platform.VulkanLayer.MontricsCapture.yml`
  para `flatpak-builder`: `id` `org.freedesktop.Platform.VulkanLayer.MontricsCapture`,
  `runtime: org.freedesktop.Platform`, `runtime-version: '26.08'`,
  `sdk: org.freedesktop.Sdk`, `sdk-extensions` com
  `org.freedesktop.Sdk.Compat.i386` e
  `org.freedesktop.Sdk.Extension.toolchain-i386`, `build-extension: true`,
  `separate-locales: false`, `appstream-compose: false` e
  `build-options.prefix: /usr/lib/extensions/vulkan/MontricsCapture`; sem
  `metainfo.xml`.
- Novas definições versionadas da extensão em `daemon-frame-capture/flatpak/`:
  dois manifestos Vulkan próprios (`montrics_capture_extension.json` e
  `montrics_capture_extension_32.json`) com `library_path` **absoluto** para a
  biblioteca da própria arquitetura dentro do prefixo da extensão, e o wrapper
  `montrics-capture-gl-extension` com `LD_PRELOAD` apontando para
  `/usr/lib/extensions/vulkan/MontricsCapture/$LIB/libmontrics_capture_shim.so`
  (token `$LIB` literal). Os manifestos e o wrapper do host
  (`montrics_capture.json`, `montrics_capture_32.json`, `montrics-capture-gl`)
  permanecem inalterados, com caminho relativo.
- `daemon-frame-capture/Makefile`: `BUILD_DIR ?= build` — objetos, bibliotecas e
  harness passam a ser gravados em `daemon-frame-capture/build/`, e `clean`
  remove esse diretório; compilador e flags de 32 bits passam a ser
  sobrescrevíveis (`CC32`, `CXX32`, `ARCH32_FLAGS` e o probe de `crtbeginS.o`)
  para o build dentro do SDK; novo alvo `install-extension` que monta o layout
  da extensão (libs 64 e 32 sem sufixo `_32`, `bin/` e
  `share/vulkan/implicit_layer.d/`).
- `daemon-frame-capture/install.sh`: passa a ler os artefatos do diretório de
  build e instala **apenas** no host (`~/.local/...`); **BREAKING** (comportamento
  observável): deixa de ler, criar, alterar ou remover qualquer arquivo sob
  `~/.var/app/com.valvesoftware.Steam`, inclusive para limpeza.
- `Makefile` raiz: novos alvos `frame-capture-build` (64/32 nativos em
  `daemon-frame-capture/build/`, incluído no agregado `build`),
  `frame-capture-clean` (incluído em `clean`) e `frame-capture-flatpak-build`
  (roda `flatpak-builder` no manifest, **fora** do agregado `build`, com
  diretório de build, estado e repositório local sob
  `daemon-frame-capture/build/flatpak/`).
- `.gitignore`: nova regra `daemon-frame-capture/build/` (as regras existentes
  de `*.o`/`*.so` permanecem); a pasta `build/` é gerada e não é versionada.
- Documentação: `daemon-frame-capture/README.md` ganha a seção da extensão
  (build, instalação a partir do repositório local, launch options de Vulkan e
  OpenGL no Steam Flatpak com caminho absoluto, e a lista de remoção manual dos
  resíduos antigos do prefixo do Steam) e `daemon-frame-capture/ACCEPTANCE.md`
  registra o aceite da extensão.

**Fora de escopo (explícito):** workflow do GitHub Actions (o manifest YAML com
`type: dir` é o que a automação futura consumirá); publicação no Flathub;
limpeza automática do prefixo do Steam pelo `install.sh` (fica manual e
documentada); remoção dos arquivos legados já instalados no host (`~/.local`);
criação ou alteração de `metainfo.xml` e declaração de licença própria do
projeto; qualquer alteração no contrato do datagrama, no shim, nos hooks GL ou
na layer Vulkan; ativação simultânea com `vulkan_layer/`.

## Capabilities

### New Capabilities

- Nenhuma.

### Modified Capabilities

- `frame-capture-layer`: novos requisitos observáveis de build (artefatos fora
  da raiz do código-fonte), de empacotamento como extensão de runtime Flatpak
  (identificador, prefixo, layout por arquitetura, manifestos com caminho
  absoluto, wrapper próprio), de ativação no Steam Flatpak por launch option,
  de instalação nativa restrita ao host e de documentação da limpeza manual do
  prefixo do Steam. Nenhum requisito existente é alterado ou removido.

## Impact

- **Código nativo:** `daemon-frame-capture/Makefile` (diretório de build,
  toolchain de 32 bits parametrizada, alvo `install-extension`);
  `daemon-frame-capture/install.sh` (sem prefixo do Steam); nenhum arquivo em
  `daemon-frame-capture/src/` ou `include/` é tocado.
- **Novos arquivos versionados:** manifest, dois manifestos Vulkan e wrapper da
  extensão em `daemon-frame-capture/flatpak/`.
- **Build do projeto:** `Makefile` raiz ganha `frame-capture-build` no agregado
  `build` (passa a compilar 64 e 32 bits da camada de captura) e
  `frame-capture-flatpak-build` fora dele; `clean` ganha `frame-capture-clean`.
- **Repositório:** `.gitignore` ignora `daemon-frame-capture/build/`; os
  artefatos hoje soltos na raiz de `daemon-frame-capture/` (`.o`/`.so`
  untracked) saem da árvore.
- **Dependências de build:** nenhuma nova dependência de runtime da camada; o
  build da extensão exige `flatpak-builder` (disponível localmente via
  `flatpak run --command=flatpak-builder org.flatpak.Builder`, versão 1.4.12),
  o SDK `org.freedesktop.Sdk//26.08` e as extensões
  `org.freedesktop.Sdk.Compat.i386//26.08` e
  `org.freedesktop.Sdk.Extension.toolchain-i386//26.08` (baixadas do Flathub na
  primeira execução).
- **Compatibilidade:** o contrato do datagrama, as variáveis de ativação e os
  caminhos de instalação no host não mudam; a única mudança de comportamento
  para quem usava a cópia no prefixo do Steam é que ela deixa de existir — a
  ativação passa a ser pela extensão de runtime.
