# Spec Delta

## REMOVED Requirements

### Requirement: Captura de quadros em processos OpenGL
**Reason**: O shim legado `vulkan_layer/gl_montrics_shim.c` (`libmontrics_gl.so`) foi substituído definitivamente pelo shim e hooks OpenGL de `daemon-frame-capture/`.
**Migration**: Usar `daemon-frame-capture/` (`montrics-capture-gl` / `libmontrics_capture_shim.so`).

### Requirement: Captura SDL sem interpor dlsym
**Reason**: O comportamento específico de `gl_montrics_shim.c` foi aposentado com a remoção de `vulkan_layer/`.
**Migration**: A captura OpenGL/GLX/EGL em `daemon-frame-capture/` segue a especificação `frame-capture-layer`.

### Requirement: Emissão do payload canônico do monitor de frames
**Reason**: A emissão do JSON de sete chaves pelo shim OpenGL legado foi descontinuada em favor dos datagramas `{pid, seq, t_ns}` de `daemon-frame-capture/`.
**Migration**: Configurar `type: frame_udp` no daemon para calcular e publicar `FrameTelemetry` a partir dos datagramas crus.

### Requirement: Formatação decimal independente de locale
**Reason**: O código C legado de formatação decimal em `gl_montrics_shim.c` foi removido com `vulkan_layer/`.
**Migration**: `daemon-frame-capture/` emite apenas inteiros em `{pid, seq, t_ns}`.

### Requirement: 1% low e descarte de descontinuidade
**Reason**: O cálculo de métricas no shim C legado foi removido com `vulkan_layer/`.
**Migration**: O cálculo de 1% low e o descarte de descontinuidades acima de `250 ms` vivem em `FrameUdpProvider` / `FrameAggregator` no daemon.

### Requirement: Ativação opt-in por processo
**Reason**: O wrapper `montrics-gl` e a variável `MONTRICS_GL_ENABLE` foram removidos com `vulkan_layer/`.
**Migration**: Utilizar `montrics-capture-gl` e `MONTRICS_CAPTURE_GL_ENABLE=1` de `daemon-frame-capture/`.

### Requirement: Caminho de apresentação sem I/O síncrono de arquivo
**Reason**: A variável `MONTRICS_GL_DEBUG` e o log em `~/montrics_gl.log` do shim legado foram removidos com `vulkan_layer/`.
**Migration**: Utilizar `daemon-frame-capture/`, sem log em arquivo no caminho de troca de buffers.

### Requirement: Disponibilidade em 32 e 64 bits e no sandbox do Steam
**Reason**: Os artefatos `libmontrics_gl.so` e `montrics-gl` em `$HOME/.local/...` e no prefixo do Steam Flatpak foram aposentados e removidos.
**Migration**: Utilizar `daemon-frame-capture/install.sh` no host e a extensão Flatpak `org.freedesktop.Platform.VulkanLayer.MontricsCapture` no Steam Flatpak.
