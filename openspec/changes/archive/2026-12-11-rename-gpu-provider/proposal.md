# Proposal

## Why

O módulo de GPU é o único que usa o sufixo `Device`, e o faz na classe **abstrata** (`GpuDevice`), enquanto quem representa o dispositivo físico é `AmdLinuxGpuDevice`. Todos os outros módulos seguem `...Provider` (`LinuxCpuProvider`, `LinuxMemoryProvider`, `LinuxNetworkProvider`, `FrameProvider` → `VulkanFrameProvider`), então o nome atual sugere uma hierarquia de dispositivo que não existe e quebra a simetria de leitura do pacote.

## What Changes

- Renomear `GpuDevice` → `GpuProvider` em `service/hardware_monitor/gpu/core.py` (base abstrata, análoga a `FrameProvider`).
- Renomear `AmdLinuxGpuDevice` → `AmdLinuxGpuProvider` em `service/hardware_monitor/gpu/linux_amd.py`.
- Atualizar importação/instanciação na factory de GPU, o re-export e `__all__` de `hardware_monitor`, os testes que instanciam o provedor AMD e as menções em `docs/service-architecture.md`.
- Nenhuma mudança de comportamento, de assinatura pública de dados ou de payload.

## Capabilities

### New Capabilities

Nenhuma — refactor puro de nomenclatura, sem mudança de comportamento observável.

### Modified Capabilities

Nenhuma. O change declara `skip_specs: true` em `.openspec.yaml`; specs descrevem comportamento, que aqui permanece idêntico.

## Impact

- `service/hardware_monitor/gpu/{core,linux_amd,factory}.py`, `service/hardware_monitor/__init__.py`.
- `service/tests/test_hardware_telemetry.py`, `service/tests/test_payload_contract.py`.
- `docs/service-architecture.md`.
- Corte limpo: `GpuDevice` some do `__all__` sem alias de compatibilidade (nenhum consumidor fora do repositório).

## Fora de escopo

- Alterar `gpu_id`, resolução PCI, seleção de vendor ou qualquer lógica de coleta.
- Renomear `GpuTelemetry`, `build_gpu_provider`, `NullTelemetryProvider` ou os arquivos de módulo (`gpu/core.py`, `gpu/linux_amd.py`).
- Introduzir alias depreciado para `GpuDevice`.
- Mexer em specs (`skip_specs: true`) ou em qualquer artefato do change `telemetry-presence`.
