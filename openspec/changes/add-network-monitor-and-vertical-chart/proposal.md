# Proposal

## Why

O layout vertical `layouts/default_240x320/layout.yml` atualmente exibe apenas blocos de CPU, GPU e FPS, embora haja espaço vertical suficiente (`320 px`) e folga de memória no LVGL (após a consolidação em `chart_multi`) para acomodar um quarto bloco de monitoramento de rede em tempo real. Atualmente, o `HardwareMonitor` e o protocolo serial não coletam nem transmitem métricas de tráfego de rede.

## What Changes

- **Coleta de rede configurável no `HardwareMonitor` (`service/hardware_monitor/`):** Adição de provedor Linux (`NetMonitor` / `LinuxNetProvider`) usando `psutil.net_io_counters(pernic=True)` para medir e somar as taxas instantâneas de download (`net_down`) e upload (`net_up`) em `KB/s` (`KiB/s`, inteiros) exclusivamente das interfaces listadas em `net_interface`, evitando contagem dupla com `lo`, bridges Docker/Podman ou túneis VPN. Quando `net_interface` estiver vazia (`[]`), o serviço registra `WARNING` listando as interfaces disponíveis e emite `0 KB/s` sem abortar o daemon.
- **Lista de interfaces e suporte a listas no `ConfigManager` (`daemon-config`):** Adição do campo `net_interface: List[str] = []` em `DaemonConfig` e suporte à serialização TOML de listas em `ConfigManager.dump_toml`.
- **Extensão retrocompatível do protocolo serial (`serial-protocol`):** Inclusão das chaves canônicas inteiras `"net_down"` e `"net_up"` (em `KB/s`) no pacote `"type": "data"` emitido pelo `SerialDevice`.
- **Quarto bloco (`NET`) no layout vertical padrão (`layouts/default_240x320/layout.yml`):** Reorganização proporcional das alturas e espaçamentos verticais (`CPU`, `GPU` e `FPS` com `72 px` e `NET` com `58 px`, gaps de `10 px`, margens de `8 px`), adicionando `net_chart` (`type: chart`, `auto_scale: true`, `y_min: 0`) com séries `net_down` e `net_up`, título `"NET"` e legendas alinhadas (`MB/s` via `"/ 1024"`).
- **Ferramentas de desenvolvimento e documentação:** Adição de `net_down`/`net_up` em `scripts/preview_layout.py`, `scripts/test_sender.py` e na tabela de telemetria de `docs/layout.md`.

### Out of Scope

- Alteração no firmware ESP32-2432S028 (o motor atual já suporta `type: chart`, expressões lineares `" / 1024"` e símbolos `↓`/`↑` em `DEFAULT_CHARSET`).
- Alteração no layout horizontal `layouts/default_320x240/layout.yml`.
- Coleta de latência ativa (ICMP/ping), contagem por processo ou monitoramento por porta/socket.

## Capabilities

### New Capabilities
- Nenhuma (estende `telemetry-collection`, `daemon-config`, `serial-protocol` e `dynamic-layout-engine`).

### Modified Capabilities
- `telemetry-collection`: Coleta de taxas instantâneas de download e upload das interfaces listadas em `net_interface` via `HardwareMonitor`.
- `daemon-config`: Adição da lista `net_interface: List[str] = []` em `DaemonConfig` e serialização de listas em `ConfigManager.dump_toml`.
- `serial-protocol`: Inclusão das chaves canônicas inteiras `net_down` e `net_up` (em `KB/s`) no payload `data`.
- `dynamic-layout-engine`: Inclusão do quarto bloco `NET` no layout vertical padrão `layouts/default_240x320/layout.yml`, suporte nos mocks de `scripts/preview_layout.py` e atualização de `docs/layout.md`.

## Impact

- `service/config/models.py`, `service/config/manager.py`, `service/hardware_monitor/` (`net/core.py`, `net/linux.py`, `hardware_monitor.py`), `service/device/serial_device.py` e `service/tests/`.
- `layouts/default_240x320/layout.yml`, `scripts/preview_layout.py`, `scripts/test_sender.py` e `docs/layout.md`.
