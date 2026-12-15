# Proposal

## Why

A telemetria de quadros do Montrics hoje depende de duas peças próprias — a camada Vulkan implícita (`vulkan_layer/vk_montrics_layer.c`) e o shim OpenGL por `LD_PRELOAD` (`vulkan_layer/gl_montrics_shim.c`) — mantidas em 32 e 64 bits e ativadas de formas distintas (opt-in no loader Vulkan, wrapper por jogo no GL). Um client MangoHud patchado pode cobrir GL e Vulkan com uma única base, mas existem duas candidatas com arquiteturas opostas e a escolha não pode ser feita por leitura de código: `mangohud-next` (client fino que recebe do server, por D-Bus, as amostras de frame, a config e o fd de overlay) e `mangohud stable 0.8.4` (client autossuficiente que já calcula FPS, frametime e 1% low). Sem medir as duas no mesmo jogo e no mesmo processo, a recomendação é palpite — e errar a base custa um patch grande sobre um upstream que pode não ter os dados necessários.

## What Changes

- Spike time-boxed, **sem implementação de produção**: os dois upstreams são clonados e pinados fora do repositório, instrumentados com emissores UDP descartáveis e medidos nos mesmos jogos GL e Vulkan.
- **Caminho A (mangohud-next)**: patch mínimo que emite frames crus (timestamp por present/acquire) por UDP; a agregação (janela de 1 s, descarte por gap, 1% low) fica num protótipo descartável fora do repositório, espelhando as regras da camada atual.
- **Caminho B (mangohud stable 0.8.4)**: patch que emite o payload canônico de sete chaves por UDP reaproveitando o que o stable já calcula; o daemon fica intocado.
- Medições comparativas: pontos de hook e tamanho do patch; o que quebra no next sem server; dados disponíveis por quadro; cobertura GL e Vulkan; qualidade do 1% low e detecção de Frame Generation; esforço de build e instalação (64 e 32 bits); churn e estabilidade do upstream.
- Entregável único: `report.md` nesta change, com medições, riscos e recomendação de base.

**Fora de escopo:** nenhum arquivo de produção do repositório é alterado ou commitado; a camada Vulkan, o shim GL e suas specs permanecem como estão e nada é aposentado; sem D-Bus e sem o server do next; sem extensão Flatpak de produção; sem mudança no daemon (o agregador do caminho A é protótipo fora do repositório); a branch `wip/opengl-dlsym-coverage` não é usada; Poly Bridge (367450) não é usado; nenhum save do usuário é tocado.

## Capabilities

### New Capabilities

Nenhuma.

### Modified Capabilities

Nenhuma.

A change declara `skip_specs: true` em `.openspec.yaml`: a investigação não altera comportamento observável do sistema, e uma delta de spec descreveria requisitos que não serão implementados (e seria mesclada em `openspec/specs/` no archive).

## Impact

- Repositório: apenas `openspec/changes/mangohud-udp-client-spike/` (artefatos de planejamento e `report.md`); `git status` permanece limpo fora disso.
- Scratch fora do repositório: `/var/home/paulo/montrics-spike/` (fontes, builds, patches, ferramentas, capturas, logs e backup).
- Efeitos reversíveis no host: manifestos e bibliotecas do spike nos diretórios de usuário do host e do sandbox do Steam, override de ambiente do Steam e launch options dos dois ou três jogos de teste, com backup e restauração de `localconfig.vdf`.
- Builds rodam no SDK Freedesktop 26.08 já instalado; nenhuma dependência nova é adicionada ao projeto e nada é instalado no host além do próprio scratch.
