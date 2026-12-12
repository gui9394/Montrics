# Tasks

## 1. Renomear classes e consumidores

- [x] 1.1 Renomear `GpuDevice` → `GpuProvider` em `service/hardware_monitor/gpu/core.py` e `AmdLinuxGpuDevice` → `AmdLinuxGpuProvider` em `service/hardware_monitor/gpu/linux_amd.py` (import e subclasse) — verificar com `poetry -C service run pytest tests/test_hardware_telemetry.py -q` no devcontainer
- [x] 1.2 Atualizar import e instanciação em `service/hardware_monitor/gpu/factory.py` para `AmdLinuxGpuProvider` — verificar com `pytest tests/test_hardware_telemetry.py tests/test_payload_contract.py -q`
- [x] 1.3 Atualizar re-export e `__all__` em `service/hardware_monitor/__init__.py` (`GpuProvider` entra, `GpuDevice` sai, sem alias) — verificar com `poetry -C service run python -c "import hardware_monitor as hm; hm.GpuProvider; assert 'GpuDevice' not in hm.__all__"`
- [x] 1.4 Atualizar imports/instanciações em `service/tests/test_hardware_telemetry.py` e `service/tests/test_payload_contract.py` — verificar com `pytest tests/test_hardware_telemetry.py tests/test_payload_contract.py -q`
- [x] 1.5 Rodar `pyright hardware_monitor` no devcontainer sem erros (instale com `poetry run pip install -q pyright` se necessário) — verificar a saída 0 errors

## 2. Documentação

- [x] 2.1 Atualizar as 4 menções em `docs/service-architecture.md` (diagrama da factory, nó do provider AMD, tabela de providers e nota de GPU sem descoberta) — verificar que `rg "GpuDevice" --glob '!openspec/changes/archive/**'` não retorna nada

## 3. Verificação final

- [x] 3.1 Rodar a suíte completa do service (`poetry -C service run pytest -q`) no devcontainer — verificar saída verde
- [x] 3.2 Validar o change com `openspec validate rename-gpu-provider --strict` — verificar a saída do comando

## Workflow follow-up

- Arquivar o change após revisão.
