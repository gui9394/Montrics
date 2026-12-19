# Spec Delta

## ADDED Requirements

### Requirement: Layout de sistema do pacote montrics-daemon-frame-capture

O pacote `montrics-daemon-frame-capture` SHALL instalar `/usr/bin/montrics-capture-gl`, os manifestos Vulkan em `/usr/share/vulkan/implicit_layer.d/montrics_capture.json` (64 bits) e `montrics_capture_32.json` (32 bits), e as bibliotecas `libmontrics_capture_shim.so`, `libmontrics_capture_gl.so` e `libmontrics_capture_vk.so` de 64 e 32 bits sob `/usr/lib/montrics-capture/`.

#### Scenario: Manifestos Vulkan de sistema com caminhos válidos
- **WHEN** os manifestos em `/usr/share/vulkan/implicit_layer.d/montrics_capture.json` e `montrics_capture_32.json` são lidos
- **THEN** cada manifesto aponta `library_path` para `libmontrics_capture_vk.so` da respectiva arquitetura sob `/usr/lib/montrics-capture/`, mantendo `functions`, `enable_environment` (`MONTRICS_CAPTURE_ENABLE=1`) e `disable_environment` (`MONTRICS_CAPTURE_DISABLE=1`)

#### Scenario: Bibliotecas de 32 e 64 bits adjacentes sem sufixo _32
- **WHEN** os diretórios de 64 bits e 32 bits sob `/usr/lib/montrics-capture/` são inspecionados
- **THEN** cada arquitetura contém `libmontrics_capture_shim.so`, `libmontrics_capture_gl.so` e `libmontrics_capture_vk.so` no mesmo diretório, permitindo ao shim carregar `libmontrics_capture_gl.so` adjacente

### Requirement: Compatibilidade de $LIB entre Debian e Fedora

O wrapper `/usr/bin/montrics-capture-gl` SHALL usar `/usr/lib/montrics-capture/$LIB/libmontrics_capture_shim.so` preservando o token literal `$LIB`, e `/usr/lib/montrics-capture/` SHALL prover caminhos válidos para `$LIB` tanto em Debian/Ubuntu (`lib/x86_64-linux-gnu` e `lib/i386-linux-gnu`) quanto em Fedora/RHEL (`lib64` e `lib`).

#### Scenario: Resolução em sistemas multiarch Debian e Ubuntu
- **WHEN** um processo de 64 bits ou 32 bits resolve `/usr/lib/montrics-capture/$LIB/libmontrics_capture_shim.so` com `$LIB` expandido para `lib/x86_64-linux-gnu` ou `lib/i386-linux-gnu`
- **THEN** ambos os caminhos apontam para a variante ELF correspondente do shim e da biblioteca OpenGL adjacente

#### Scenario: Resolução em sistemas multilib Fedora e RHEL
- **WHEN** um processo de 64 bits ou 32 bits resolve `/usr/lib/montrics-capture/$LIB/libmontrics_capture_shim.so` com `$LIB` expandido para `lib64` ou `lib`
- **THEN** `/usr/lib/montrics-capture/lib64/` aponta para as bibliotecas de 64 bits e `/usr/lib/montrics-capture/lib/` expõe as bibliotecas de 32 bits sem conflitar com os subdiretórios multiarch

### Requirement: Preservação do install.sh local e da extensão Flatpak

A adição do empacotamento `.deb`/`.rpm` SHALL NOT alterar o comportamento nem os destinos de `daemon-frame-capture/install.sh`, do wrapper local `daemon-frame-capture/montrics-capture-gl` nem o comportamento funcional da extensão Flatpak, que SHALL residir sob `daemon-frame-capture/packaging/flatpak/`.

#### Scenario: Instalação local via install.sh inalterada
- **WHEN** `daemon-frame-capture/install.sh` e os testes de `daemon/tests/test_frame_capture_wrapper.py` são executados
- **THEN** a instalação local continua usando `~/.local/` e todos os testes do wrapper local passam sem alteração de contrato

#### Scenario: Extensão Flatpak preservada sob packaging/flatpak/
- **WHEN** os arquivos sob `daemon-frame-capture/packaging/flatpak/` e as referências em `Makefile` e `daemon-frame-capture/Makefile` são inspecionados
- **THEN** o manifest (`sources[0].path: ../..`), o wrapper e os manifestos Vulkan da extensão Flatpak mantêm exatamente o mesmo build e conteúdo instalado
