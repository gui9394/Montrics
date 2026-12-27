## Context

Não existe `.github/`. Os testes do daemon já se adaptam ao host: no Windows os scripts shell da captura e as pastas PCI com `:` são pulados; no Linux eles rodam. O build de `daemon-frame-capture` exige gcc, multilib e `libvulkan-dev`. O firmware usa PlatformIO no ambiente `esp32dev`.

## Goals / Non-Goals

**Goals:**

- A mesma suíte `poetry run pytest tests` em Ubuntu e Windows, com Poetry 2.4.1, igual ao lock.
- Compilar as bibliotecas de captura 64 e 32 bits só no Ubuntu.
- Compilar o firmware ESP32 só no Ubuntu, com cache de `~/.platformio`.

**Non-Goals:**

- Provar NVML real, serial ou quadros de jogo.
- Construir Flatpak ou pacotes.

## Decisions

1. **Três jobs, não um script por sistema.** `daemon-tests` usa matriz `ubuntu-latest` e `windows-latest` com `fail-fast: false`. `frame-capture` e `firmware` são jobs Linux separados, para uma falha de compilação não esconder a falha da suíte.
2. **Poetry pelo `pip`, não pela imagem do DevContainer.** O runner não tem o container do projeto. `poetry.toml` já pede venv no projeto, então `poetry install` dentro de `daemon/` basta nos dois sistemas.
3. **Disparo em todo push e pull request**, com concurrency por ref para cancelar a execução anterior do mesmo branch.

## Risks / Trade-offs

- [PlatformIO baixa o toolchain na primeira vez] → cache em `~/.platformio` e timeout de 30 minutos.
- [O job Windows não compila a captura] → é o contrato: aquele código não tem alvo Windows.

## Migration Plan

Nenhuma migração. O workflow passa a valer no próximo push do branch.

## Open Questions

Nenhuma.
