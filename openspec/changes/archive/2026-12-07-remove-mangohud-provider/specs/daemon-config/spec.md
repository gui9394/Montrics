## REMOVED Requirements

### Requirement: Seleção configurável da fonte de telemetria de quadros
**Reason**: O provedor `MangoHudFrameMonitor` foi descontinuado por não funcionar adequadamente, restando apenas `VulkanFrameMonitor` como fonte de telemetria de quadros.
**Migration**: Remover `frame_source` de `DaemonConfig`; chaves `frame_source` existentes em `config.toml` antigos continuam sendo ignoradas com segurança por `DaemonConfig.from_dict`.
