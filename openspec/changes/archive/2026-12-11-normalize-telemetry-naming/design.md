# Design

## Context

Ver `proposal.md` - Why. Estrutura atual:

```text
TelemetryProvider
  CpuMonitor ------> BaseCpuProvider ----> LinuxCpuProvider.read()
  MemoryMonitor --> BaseMemoryProvider -> LinuxMemoryProvider.read()
  NetMonitor -----> BaseNetProvider ----> LinuxNetProvider.read()
  GpuMonitor -----> GpuDevice ----------> AmdLinuxGpuDevice.read()
  FrameMonitor (ABC) -> VulkanFrameMonitor (direto)
```

- Os wrappers escolhem a plataforma em `__init__`, guardam um delegate e só encaminham `acquire()`.
- `read()` é a leitura interna; `acquire()` é o contrato.
- O alvo é Linux e cada componente tem uma única implementação de plataforma.
- Layouts e payload usam `net` como **id**, não como tipo.

## Goals / Non-Goals

**Goals:**

- Uma única camada de provider: a implementação de plataforma cumpre o contrato.
- Factory por componente concentra a escolha de SO e o fallback.
- `acquire()` como única leitura; `read()` e os wrappers desaparecem.
- Nominais curtos e sem colisão: `LinuxCpuProvider`, `LinuxNetworkProvider`, `AmdLinuxGpuDevice`, `VulkanFrameProvider`.
- Preservar id `net`, layouts, payload, comportamento de zeros e falhas de GPU.

**Non-Goals:**

- Criar factories de classe com estado; factory é função.
- Renomear `ComponentMonitor`, `ComponentPolicy` ou `HardwareMonitor`.
- Alterar o contrato `TelemetryProvider`, o formato do payload ou o protocolo.
- Renomear ids de monitor configurados pelo usuário.
- Tocar em layouts, scripts ou firmware.

## Decisions

### D1. Provider de plataforma implementa o contrato; wrapper vira factory

```text
TelemetryProvider
  LinuxCpuProvider
  LinuxMemoryProvider
  LinuxNetworkProvider
  AmdLinuxGpuDevice
  FrameProvider (ABC) -> VulkanFrameProvider
  NullTelemetryProvider

build_cpu_provider() / build_memory_provider() / build_network_provider() / build_gpu_provider()
        |
        v
  ComponentMonitor(provider)
```

Cada provider de plataforma declara `telemetry_type` e implementa `acquire()` retornando a dataclass canônica. A factory faz apenas:

```python
def build_cpu_provider(socket_id: int = 0) -> TelemetryProvider:
    if sys.platform.startswith("linux"):
        from .linux import LinuxCpuProvider
        return LinuxCpuProvider(socket_id=socket_id)
    return NullTelemetryProvider(CpuTelemetry)
```

**Rationale:** elimina um encaminhamento, um ABC de leitura por componente e o estado de delegate. A escolha de SO fica em um ponto explícito.

**Alternativas:** manter o wrapper (duplica o contrato e a ambiguidade); factory de classe (cerimônia sem estado); seleção de SO no registry (espalha conhecimento de plataforma por componente).

### D2. Nomes curtos depois da colapso

| Papel | Nome |
|---|---|
| Contrato | `TelemetryProvider` |
| Provider de plataforma | `LinuxCpuProvider`, `LinuxMemoryProvider`, `LinuxNetworkProvider`, `AmdLinuxGpuDevice`, `VulkanFrameProvider` |
| Frame abstrato | `FrameProvider` |
| Fallback | `NullTelemetryProvider` |
| Factory | `build_cpu_provider()`, `build_memory_provider()`, `build_network_provider()`, `build_gpu_provider()` |
| Schema | `CpuTelemetry`, `MemoryTelemetry`, `NetworkTelemetry`, `GpuTelemetry`, `FrameTelemetry` |

**Rationale:** o sufixo `TelemetryProvider` em cada classe era necessário para distinguir o wrapper do leitor. Com uma única camada, `LinuxCpuProvider` é inequívoco e curto. `AmdLinuxGpuDevice` mantém “Device” porque carrega identidade (`gpu_id`, `name`) e é descoberto por um finder; ele implementa o contrato, mas não é um wrapper.

**Alternativa:** `LinuxCpuTelemetryProvider` etc.; explícito, porém redundante com a base e 27–30 caracteres por classe.

### D3. `NullTelemetryProvider` preserva o fallback de zeros

`NullTelemetryProvider(telemetry_type)` implementa `acquire()` devolvendo `telemetry_type()`. É usado por factories em SO sem implementação e por `build_gpu_provider()` quando nenhuma GPU é detectada. O comportamento atual de zeros é preservado sem uma classe nula por componente.

**Alternativa:** falhar rápido em SO não-Linux. Mais simples, mas muda o comportamento atual de degradação para zeros e quebra testes/uso fora do Linux.

### D4. `network` é tipo; `net` é id

- Módulo `net/` → `network/`; tipo `"net"` → `"network"`; classes `LinuxNetworkProvider` e `NetworkTelemetry`.
- `default_monitors["net"] = {"type": "network", ...}`; id `net` preservado.
- `type: net` é rejeitado (corte seco), sem alias nem migração.
- Layouts, scripts e payload continuam `net`.

**Rationale:** tipo é vocabulário do provedor; id é chave de roteamento da configuração e dos layouts. Separar os dois elimina a ambiguidade sem tocar em assets.

**Alternativas:** renomear o id (quebraria layouts); manter `type: net` (mantém o termo); aceitar ambos (caminho legado).

### D5. GPU: factory OS → vendor; tipo `gpu`

`gpu/factory.py` concentra a decisão antes de instanciar:

```python
def build_gpu_provider(gpu_id: str) -> TelemetryProvider:
    if not sys.platform.startswith("linux"):
        return NullTelemetryProvider(GpuTelemetry)
    gpu_id = gpu_id.strip().lower()
    if not gpu_id:
        logger.warning("gpu_id is not configured; GPU telemetry will be zeroed.")
        return NullTelemetryProvider(GpuTelemetry)
    device_dir = resolve_pci_device(gpu_id)  # valida formato e existência
    vendor = read_vendor(device_dir)         # /sys/bus/pci/devices/<id>/vendor
    if vendor == "0x1002":
        from .linux_amd import AmdLinuxGpuDevice
        return AmdLinuxGpuDevice(gpu_id, device_dir=device_dir)
    raise ValueError(f"Unsupported GPU vendor {vendor} for gpu_id {gpu_id}")
```

- `0x1002` (AMD) tem implementação; `0x10de` (NVIDIA) e `0x8086` (Intel) ficam reservados no mapa e falham com `ValueError` até existir implementação.
- `GpuDevice` herda `TelemetryProvider`, declara `telemetry_type = GpuTelemetry` e exige `acquire()`; `AmdLinuxGpuDevice` resolve os atributos no `device_dir`, sem `read()` e sem `name`.
- `gpu_id` vazio ou SO não-Linux devolve `NullTelemetryProvider(GpuTelemetry)`; vazio registra `WARNING`.
- Formato PCI inválido, caminho inexistente ou vendor sem implementação levantam `ValueError`.
- `GpuDeviceFinder`, `AmdLinuxGpuDeviceFinder`, `find_gpus()`, `lspci`, detecção de vendor por varredura e validação de múltiplas GPUs são removidos.
- O tipo de config passa de `amd_gpu` para `gpu`; o id padrão continua `gpu`, então `gpu.*` nos layouts não muda.
- `device_dir`/`sysfs_root` são injetáveis nos testes com `tmp_path`.

**Rationale:** SO sozinho não determina a implementação de GPU; o fabricante é a segunda dimensão. A factory é a camada explícita que faz as duas decisões sem colocar lógica de plataforma no registry nem nos providers. Ler `vendor` de um dispositivo fixo não é descoberta.

**Alternativas:** manter `amd_gpu` e validar vendor só como sanidade (não prepara NVIDIA/Intel); escolher a classe no registry (espalha vendor por configuração); implementar NVIDIA/Intel agora (fora de escopo).

### D6. Frame permanece direto

`FrameMonitor` → `FrameProvider` (ABC) e `VulkanFrameMonitor` → `VulkanFrameProvider`. `FrameProvider` mantém `receive_telemetry()` como seam da fonte de eventos e `acquire()` concreto. Não há factory porque só existe uma fonte e não há escolha de SO.

### D7. Vocabulário de coleção alinhado ao que existe

- `MonitorRegistry` → `ComponentRegistry`; `create_slot()` → `create_component()`.
- `HardwareMonitor.slots`/`_build_slots()` → `components`/`_build_components()`; parâmetro `slots=` → `components=`.
- `slots.py` → `component_monitor.py`; logger `hardware_monitor.slots` → `hardware_monitor.component_monitor`.
- Builders do registry chamam as factories; `ComponentBuilder` e `build_default_registry()` permanecem.

**Rationale:** “slot” e “monitor registry” não descrevem mais o domínio; o registry cria `ComponentMonitor` a partir de providers.

### D8. Specs descrevem comportamento, não classes

- `daemon-config`: monitores padrão `net` com `type: network` e `gpu` com `type: gpu`.
- `telemetry-collection`: provedor de rede `network`; o requisito de frames deixa de citar `VulkanFrameMonitor`, usando apenas “o provedor”; GPU resolve PCI ID fixo, escolhe o fabricante na factory e trata id vazio/inválido.
- `dynamic-layout-engine` e `serial-protocol`: sem delta, porque `net.*`, `gpu.*`, `"net"` e `"gpu"` são ids/payload.

## Risks / Trade-offs

- **Config existente com `type: net` deixa de iniciar** → erro explícito de tipo inválido; documentar `type: network` e manter o id `net`.
- **GPU muda de hierarquia e perde descoberta** (`GpuDevice` vira provider, finder/`lspci` saem) → atualizar testes e type hints; id vazio mantém zeros, id inválido falha e vendor sem implementação falha com `ValueError`.
- **Dois cortes de config no mesmo change** (`net` → `network`, `amd_gpu` → `gpu`) → documentar ambos; os ids `net`/`gpu` e os layouts não mudam.
- **Imports circulares nas factories** → import lazy da implementação de plataforma dentro da função; o módulo `core` só depende de `base` e da dataclass.
- **`NullTelemetryProvider` atribui `telemetry_type` na instância** enquanto a base declara `ClassVar` → o slot lê via `provider.telemetry_type`; o teste de contrato cobre o caminho.
- **Logger e módulo renomeados quebram `caplog`** → atualizar filtros junto com `component_monitor.py`.
- **Testes de CPU/memória/rede/GPU que instanciam wrappers** → migrar para factories e providers de plataforma; testes de plataforma chamam `acquire()`.
- **Nomes `Device` que implementam o contrato** → documentar que `AmdLinuxGpuDevice` é provider e dispositivo ao mesmo tempo; não criar wrapper só para o sufixo.
- **Renomear chaves de layout por engano** → o change não toca `layouts/`; o teste de preview continua como guarda.

## Migration Plan

1. Adicionar `NullTelemetryProvider` em `base.py` e exportá-lo.
2. CPU: `LinuxCpuProvider` implementa o contrato; criar `build_cpu_provider`; remover `BaseCpuProvider` e `CpuMonitor`; atualizar registry e testes.
3. Memória e rede: mesmo padrão; mover `net/` para `network/` e trocar o tipo.
4. GPU: `GpuDevice` herda o contrato; criar `gpu/factory.py` com `build_gpu_provider` (SO → vendor → implementação); `AmdLinuxGpuDevice.acquire()` lê `/sys/bus/pci/devices/<gpu_id>`; trocar o tipo `amd_gpu` por `gpu`; remover `GpuMonitor`, finder e `lspci`.
5. Frame: `FrameProvider`/`VulkanFrameProvider`.
6. Registry/módulo: `ComponentRegistry`, `components`, `component_monitor.py`.
7. Documentação e testes de contrato.
8. Verificar `make daemon-tests` e `openspec validate normalize-telemetry-naming`.

Rollback: reverter o commit; sem estado persistido nem mudança de fio. Configs editadas para `network` precisariam voltar a `net`.

## Open Questions

Nenhuma pendente que altere specs, abordagem ou tarefas.
