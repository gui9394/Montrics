# Design

## Context

Durante a transição para a camada `daemon-frame-capture/` (baseada no MangoHud), o projeto manteve em paralelo a camada legada em `vulkan_layer/` (`vk_montrics_layer.c` e `gl_montrics_shim.c`), o provedor Python `VulkanFrameProvider` (`service/hardware_monitor/frame/vulkan_layer.py`) e o tipo de monitor `"vulkan_frame"` como padrão em `default_monitors()`. Com a `daemon-frame-capture/` validada em jogos Vulkan e OpenGL (inclusive Steam Flatpak) e os artefatos antigos já removidos manualmente do host e do prefixo Steam pelo mantenedor, a camada legada não precisa mais coexistir no repositório.

## Goals / Non-Goals

**Goals:**
- Remover integralmente o diretório `vulkan_layer/`, `VulkanFrameProvider` e o tipo `"vulkan_frame"`.
- Tornar `{"type": "frame_udp", "port": 9881}` o padrão de `default_monitors()["frame"]` em `service/config/models.py`.
- Rejeitar explicitamente `"vulkan_frame"` tanto na validação de configuração (`validate_monitors_map`) quanto no `ComponentRegistry` do `HardwareMonitor`, sem alias nem migração automática.
- Desacoplar o `Makefile`, os testes em `service/tests/`, o `README.md`, `docs/service-architecture.md` e as specs OpenSpec de qualquer dependência da camada antiga.

**Non-Goals:**
- Alterar o comportamento de runtime, protocolo UDP `{pid, seq, t_ns}` ou build/instalação de `daemon-frame-capture/`.
- Criar scripts ou tarefas de limpeza de arquivos residuais no host ou no prefixo do Steam Flatpak (etapa já feita pelo usuário).
- Manter compatibilidade retroativa com arquivos `config.yml` que ainda declarem `type: vulkan_frame`.
- Alterar firmware ESP32, layouts ou protocolo MessagePack serial.

## Decisions

### 1. Remoção estrita sem alias nem fallback para `vulkan_frame`
- **Decisão:** Remover `"vulkan_frame"` de `SUPPORTED_MONITOR_TYPES` (`service/config/models.py`) e de `build_default_registry()` (`service/hardware_monitor/hardware_monitor.py`), sem mapear `"vulkan_frame"` para `"frame_udp"`.
- **Justificativa:** O aplicativo está em desenvolvimento para uso exclusivo no ambiente do mantenedor, que optou por remoção limpa sem código de compatibilidade. Qualquer `config.yml` antigo com `type: vulkan_frame` falhará explicitamente com `ValueError` no carregamento ou na construção do componente.
- **Alternativa descartada:** Converter silenciosamente `"vulkan_frame"` para `"frame_udp"` em `DaemonConfig.from_dict()` ou `ComponentRegistry`. Descartada por manter dívida técnica e mascarar configurações obsoletas.

### 2. Substituição direta do monitor padrão `frame` e remoção de `VulkanFrameProvider`
- **Decisão:** Alterar `default_monitors()["frame"]` para `{"type": "frame_udp", "port": 9881}`, deletar `service/hardware_monitor/frame/vulkan_layer.py`, remover `VulkanFrameProvider` de `service/hardware_monitor/__init__.py` (`__all__` e import) e remover `os`, `DEFAULT_VULKAN_PORT`, `VulkanFrameProvider` e `_build_vulkan_frame` de `service/hardware_monitor/hardware_monitor.py`.
- **Justificativa:** `FrameUdpProvider` já implementa `FrameProvider` e publica o mesmo dataclass canônico `FrameTelemetry` (sete chaves, incluindo `fg_active=False` por padrão e `idle_timeout=2.0` s no `ComponentMonitor.listening`). Não há alteração necessária no `SerialDevice` nem nos layouts existentes.
- **Preservação de cobertura em testes:** O único teste não específico de Vulkan em `service/tests/test_vulkan_layer.py` (`test_daemon_config_ignores_unknown_device_keys`) será migrado para `service/tests/test_config.py` antes da exclusão de `test_vulkan_layer.py`; em `service/tests/test_payload_contract.py`, `VulkanFrameProvider` será substituído por `FrameUdpProvider(port=0)` para preservar a verificação de contrato de `FrameTelemetry`. Em `service/tests/test_frame_udp_provider.py`, o teste `test_defaults_without_reading_layer_env` será ajustado para remover a menção à variável legada `MONTRICS_LAYER_PORT` (mantendo a verificação com `MONTRICS_CAPTURE_PORT` de que `FrameUdpProvider` usa apenas a porta configurada no construtor).

### 3. Aposentadoria das capabilities OpenSpec legadas
- **Decisão:** Declarar `retire_capabilities: true` em `.openspec.yaml` desta change e remover todos os requisitos de `vulkan-telemetry-layer` e `opengl-telemetry-shim` via `## REMOVED Requirements` nos respectivos delta specs.
- **Justificativa:** O OpenSpec exige autorização explícita (`retire_capabilities: true`) para que `openspec archive` remova os arquivos `openspec/specs/vulkan-telemetry-layer/spec.md` e `openspec/specs/opengl-telemetry-shim/spec.md` ao remover o último requisito de cada capability.
- **Manutenção do cenário de payload legado em `frame_udp`:** O cenário `Payload de outro contrato` em `openspec/specs/telemetry-collection/spec.md` (sobre `FrameUdpProvider` ignorar datagramas no formato antigo de sete chaves) permanece intacto, pois descreve a robustez do parser de `frame_udp` contra payloads estranhos ao contrato `{pid, seq, t_ns}`.

### 4. Limpeza de `Makefile`, `README.md`, `docs/service-architecture.md` e `openspec/config.yaml`
- **Decisão:** Remover `vulkan-layer-build`, `vulkan-layer-install` e `vulkan-layer-clean` do `Makefile` e ajustar `build` (`frame-capture-build firmware-esp32-2432s028-build`) e `clean` (`frame-capture-clean firmware-esp32-2432s028-clean`). Atualizar `README.md` (substituindo seções da `vulkan_layer/`, `montrics-gl` e `config.toml` pela documentação de `daemon-frame-capture/` e `config.yml`), `docs/service-architecture.md` (removendo `VulkanFrameProvider` e `vulkan_frame` do diagrama, tabela e notas) e a linha de `vulkan_layer/` em `openspec/config.yaml`.
- **Premissa:** Em `daemon-frame-capture/README.md`, `daemon-frame-capture/ACCEPTANCE.md` e `openspec/specs/frame-capture-layer/spec.md`, as menções históricas a `vulkan_layer/` ou resíduos legados existem apenas como contexto de aceitação/não-colisão e guia de limpeza manual, não sendo modificadas por esta change (fora de escopo).

## Risks / Trade-offs

- **Quebra explícita para `config.yml` existente com `type: vulkan_frame`:** Ao iniciar o daemon com um `~/.config/Montrics/config.yml` antigo que ainda tenha `frame: {type: vulkan_frame, port: 9881}`, o daemon levantará `ValueError` até que o usuário troque `type: vulkan_frame` para `type: frame_udp` (ou recrie o arquivo). Como se trata de ambiente único em desenvolvimento e decisão explícita do usuário, o risco é aceito.
- **Execução de build C/C++ em `make check`:** Fora do DevContainer, `make frame-capture-build` e `make firmware-esp32-2432s028-build` dependem de `podman`/`docker` com a imagem `montrics-devcontainer:latest` (ou `USE_CONTAINER=0` dentro do container). Os checks por tarefa nos testes Python usarão `.venv/bin/pytest` diretamente em `service/` para execução imediata.
