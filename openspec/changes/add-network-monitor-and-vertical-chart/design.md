# Design

## Context

Após a mudança `chart-multi-and-canonical-units`, o layout vertical `layouts/default_240x320/layout.yml` utiliza 1 `chart_multi` para CPU e 1 `chart_multi` para GPU, liberando margem no pool de `48 KB` do LVGL, enquanto o protocolo serial opera com unidades base inteiras canônicas. O `HardwareMonitor` (`service/hardware_monitor/hardware_monitor.py`) atualmente agrega tuplas `(CpuTelemetry, GpuTelemetry, FrameTelemetry)` em thread dedicada de polling sem provedor de rede.

## Goals / Non-Goals

**Goals:**
- Estender `HardwareMonitor` com um subpacote `net/` (`NetMonitor`, `LinuxNetProvider`, `NetworkTelemetry`) seguindo o mesmo padrão de `cpu/` e `gpu/`.
- Permitir selecionar explicitamente uma ou mais interfaces via `net_interface: List[str]` em `config.toml` (evitando contagem dupla com Docker/Podman/VPN/loopback) e seguir o padrão não-bloqueante de `device_serial_port` quando não configurado.
- Emitir `net_down` e `net_up` em `KB/s` (`KiB/s`, `int`) no payload `data` do `SerialDevice`, sem alterações no firmware ESP32.
- Acomodar o 4º bloco (`NET`) em `layouts/default_240x320/layout.yml` (`240x320`) mantendo legibilidade e alinhamento exato das legendas.

**Non-Goals:**
- Alterar o firmware ESP32-2432S028 ou o layout horizontal `layouts/default_320x240/layout.yml`.
- Adicionar métricas de latência/ping ou filtros por processo.

## Decisions

### 1. Configuração `net_interface` como lista em `DaemonConfig` e `ConfigManager`
- **Escolha:** Adicionar `net_interface: List[str] = field(default_factory=list)` (padrão `[]`) em `service/config/models.py`. Em `DaemonConfig.from_dict()`, normalizar para lista caso uma string simples não vazia seja informada por engano. Em `ConfigManager.dump_toml()`, adicionar serialização de `list` para arrays TOML (`net_interface = []` / `net_interface = ["enp4s0", "wlp5s0"]`).
- **Comportamento quando vazia (`[]`):** Segue o padrão não-bloqueante de `device_serial_port` — na inicialização do `LinuxNetProvider`, registra `WARNING` listando as interfaces disponíveis em `psutil.net_io_counters(pernic=True)` orientando o preenchimento de `net_interface` em `config.toml`, sem impedir o daemon de iniciar (preservando layouts que não exibem rede, como `default_320x240`).

### 2. Estrutura do provedor `net/` e cálculo de taxa
- **Escolha:** Criar `service/hardware_monitor/net/{__init__.py, core.py, linux.py}` expondo `NetworkTelemetry(rx_bytes_per_sec: int, tx_bytes_per_sec: int)` e `NetMonitor(config)`.
- **Cálculo:** Na primeira leitura, armazena `(_last_rx, _last_tx, time.monotonic())` e retorna `(0, 0)`. Nas leituras seguintes, mede `dt = max(1e-3, now - _last_ts)` e calcula `int(max(0, curr_rx - _last_rx) / dt)` (idem para `tx`).
- **Seleção estrita:** Lê `psutil.net_io_counters(pernic=True)` e soma os contadores **apenas** das chaves presentes em `config.net_interface`. Se uma interface configurada estiver ausente no instante da leitura, ignora sem falhar (registrando aviso único caso nenhuma das interfaces configuradas exista).
- **Alternativas consideradas:** *Autodetecção ou exclusão apenas de `lo`* — incluiria bridges Docker (`docker0`, `veth*`, `br-*`) ou túneis VPN (`tun*`, `wg*`), causando contagem dupla com a interface física. A lista explícita elimina ambiguidades.

### 3. Extensão da tupla do `HardwareMonitor`
- **Escolha:** Alterar `_fetch_telemetry()` e `get_telemetry()` em `HardwareMonitor` para retornar uma 4-tupla `(CpuTelemetry, GpuTelemetry, FrameTelemetry, NetworkTelemetry)` e atualizar `SerialDevice._format_telemetry_payload` e testes/mocks (`test_serial_device.py`).

### 4. Unidades canônicas (`KB/s`) e exibição (`MB/s`)
- **Escolha:** `SerialDevice` envia `net_down = round(net.rx_bytes_per_sec / 1024)` e `net_up = round(net.tx_bytes_per_sec / 1024)` como inteiros canônicos (`KB/s`). No `layout.yml`, os rótulos exibem `"net_down / 1024"` e `"net_up / 1024"` com `format: "%.1f"` e unidade `MB/s` (consistente com `ram_use / 1024` para `GB`), enquanto `net_chart` plota `KB/s` em `type: chart` (`auto_scale: true`, `y_min: 0`).

### 5. Distribuição geométrica em `layouts/default_240x320/layout.yml`
- **Orçamento vertical (`320 px`):**
  - Margem superior/inferior: `8 px` (`y = 8..311`).
  - `CPU` (`y = 8`, `h = 72`, `8..79`): passo uniforme `20 px` nas legendas (`val y = 5, 25, 45, 65`).
  - Gap `10 px`.
  - `GPU` (`y = 90`, `h = 72`, `90..161`): passo uniforme `20 px` nas legendas (`val y = 87, 107, 127, 147`).
  - Gap `10 px`.
  - `FPS` (`y = 172`, `h = 72`, `172..243`): passo uniforme `20 px` nas legendas (`val y = 169, 189, 209, 229`).
  - Gap `10 px`.
  - `NET` (`y = 254`, `h = 58`, `254..311`): título `"NET"` no canto inferior esquerdo do gráfico (`y = 295`), `net_chart` (`type: chart`, `auto_scale: true`, `y_min: 0`) com `net_up` (`#FFFFFF`) e `net_down` (`#ED1C24`, desenhada por cima), e legendas de 2 linhas alinhadas às bordas de `254..311` (`val y = 251` e `val y = 297`).
- **Largura horizontal no bloco `NET`:** Com `unit` `"MB/s"`, posicionar `val` em `x: -44` (`align: top_right`) e `unit` em `x: 200` (`align: top_left`), garantindo margem confortável dos gráficos (validável diretamente no preview PNG).

## Risks / Trade-offs

- **Usuário esquece de preencher `net_interface` ao usar `default_240x320/layout.yml`** → **Mitigation:** O log na inicialização exibe explicitamente as interfaces disponíveis no host para facilitar copiar o nome (`enp4s0`, `wlp5s0`, etc.) para `config.toml`, e `net_down`/`net_up` permanecem em `0` até o preenchimento.
- **Largura da unidade `"MB/s"` no bloco `NET` próximo de valores grandes (`100.0`)** → **Mitigation:** Ajustar `x` / `w` no `layout.yml` e inspecionar visualmente via `scripts/preview_layout.py`.
