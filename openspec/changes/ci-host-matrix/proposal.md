## Why

O daemon passou a ter comportamento distinto no Linux e no Windows, e a captura de quadros e o firmware continuam sendo builds nativos. Sem um workflow, essa diferença só aparece na máquina de quem está editando.

## What Changes

- Um workflow do GitHub Actions roda `pytest` do daemon em `ubuntu-latest` e `windows-latest`.
- No Linux, o mesmo workflow compila `daemon-frame-capture` em 64 e 32 bits e o firmware `esp32dev`.
- Flatpak, pacotes `.deb`/`.rpm`, gravação da placa e leitura de GPU física ficam de fora.

## Capabilities

### New Capabilities

- `continuous-integration`: o que cada runner hospedado precisa provar a cada push e pull request.

### Modified Capabilities

Nenhuma.

## Impact

- Arquivo novo: `.github/workflows/ci.yml`.
- Não altera o daemon, o firmware nem a camada de captura.

## Out of scope

- Runner self-hosted com a GTX ou a porta COM.
- Extensão Flatpak, `nfpm` e `openspec validate` no CI.
- Publicação de pacote ou deploy.
