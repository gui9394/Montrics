## ADDED Requirements

### Requirement: Suíte do daemon em Linux e Windows

Cada push e cada pull request SHALL executar `pytest` do daemon em um runner `ubuntu-latest` e em um runner `windows-latest`. Os dois jobs SHALL usar Python 3.11 e Poetry 2.4.1, instalando as dependências a partir de `daemon/poetry.lock`. A falha de um sistema SHALL NOT cancelar o outro.

#### Scenario: Push dispara os dois sistemas

- **WHEN** um commit é enviado ao repositório
- **THEN** o GitHub Actions inicia um job de testes do daemon no Ubuntu e outro no Windows, e cada um executa `poetry run pytest tests` dentro de `daemon/`

#### Scenario: Falha isolada no Windows

- **WHEN** a suíte falha no runner Windows e passa no Ubuntu
- **THEN** o job Windows fica vermelho e o job Ubuntu conclui, sem ser cancelado por causa da outra falha

### Requirement: Build nativo só no Linux

O workflow SHALL compilar `daemon-frame-capture` em 64 e 32 bits e o firmware PlatformIO `esp32dev` em um runner Ubuntu. Esses builds SHALL NOT ser exigidos no runner Windows.

#### Scenario: Bibliotecas de captura

- **WHEN** o job de captura roda no Ubuntu
- **THEN** `make -C daemon-frame-capture clean all 32` termina com sucesso, produzindo as bibliotecas 64 e 32 bits

#### Scenario: Firmware ESP32

- **WHEN** o job de firmware roda no Ubuntu
- **THEN** `pio run -d device-firmware/ESP32-2432S028 -e esp32dev` termina com sucesso

#### Scenario: Windows não compila a captura

- **WHEN** o workflow roda no runner Windows
- **THEN** esse runner executa apenas a suíte do daemon e não invoca `make` de `daemon-frame-capture` nem o PlatformIO
