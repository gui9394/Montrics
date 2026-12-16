# Spec Delta

## REMOVED Requirements

### Requirement: Interceptação de quadros nativos e de saída
**Reason**: A camada implícita Vulkan legada (`vulkan_layer/`) foi substituída definitivamente por `daemon-frame-capture/` baseada no MangoHud e pelo provedor `frame_udp` no daemon.
**Migration**: Usar `daemon-frame-capture/` (`MONTRICS_CAPTURE_ENABLE=1`) com um monitor `type: frame_udp` em `config.yml`.

### Requirement: Emissão UDP independente de locale
**Reason**: A emissão legada de JSON de sete chaves por `vk_montrics_layer.c` foi removida junto com `vulkan_layer/`.
**Migration**: A camada `daemon-frame-capture/` emite datagramas inteiros `{pid, seq, t_ns}` independentes de locale para `FrameUdpProvider`.

### Requirement: Caminho crítico de apresentação sem I/O síncrono de arquivo por padrão
**Reason**: O módulo `vk_montrics_layer.c` e a variável `MONTRICS_LAYER_DEBUG` foram removidos com `vulkan_layer/`.
**Migration**: Utilizar `daemon-frame-capture/`, que não realiza I/O de arquivo de log no caminho crítico de apresentação.

### Requirement: Ativação opt-in da camada implícita
**Reason**: Os manifestos `montrics_telemetry.json` / `montrics_telemetry_32.json` e as variáveis `MONTRICS_LAYER_ENABLE` / `MONTRICS_LAYER_DISABLE` pertenciam exclusivamente à camada removida.
**Migration**: Utilizar `MONTRICS_CAPTURE_ENABLE=1` e `MONTRICS_CAPTURE_DISABLE=1` dos manifestos de `daemon-frame-capture/`.

### Requirement: Instalação dos manifestos opt-in nas duas cópias
**Reason**: O script `vulkan_layer/install.sh` foi removido; a limpeza local no host e no Steam Flatpak já foi concluída manualmente.
**Migration**: Utilizar `daemon-frame-capture/install.sh` no host e a extensão Flatpak `org.freedesktop.Platform.VulkanLayer.MontricsCapture` no Steam Flatpak.

### Requirement: Descarte de janela aberta por descontinuidade de apresentação
**Reason**: O cálculo de janelas e descarte de descontinuidade em C na `vulkan_layer/` foi movido para `FrameAggregator` (`frame_udp`) no daemon Python.
**Migration**: A regra equivalente de descarte acima de `250 ms` é mantida em `telemetry-collection` pelo provedor `frame_udp`.
