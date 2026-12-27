## ADDED Requirements

### Requirement: Nome do equipamento no payload

Os monitores `cpu` e `gpu` SHALL publicar `name` com o nome comercial deste host, sem `(R)`, `(TM)` nem sufixo de clock, com no máximo 20 caracteres, para não alcançar a coluna do clock. Sem leitura, `name` SHALL ser `""`, salvo uma GPU AMD detectada, que publica `AMD GPU`.

#### Scenario: Processador com sufixo de marketing

- **WHEN** o Windows informa `Intel(R) Core(TM) i5-10400F CPU @ 2.90GHz`
- **THEN** `cpu.name` é `Intel Core i5-10400F`

#### Scenario: GPU NVIDIA

- **WHEN** a NVML informa `NVIDIA GeForce RTX 3060` para o `gpu_id` configurado
- **THEN** `gpu.name` é `NVIDIA RTX 3060`

#### Scenario: GPU AMD no Linux sem product_name

- **WHEN** o sysfs tem `device` e `revision` e a tabela `amdgpu.ids` do sistema lista `AMD Radeon RX 6600 XT`
- **THEN** `gpu.name` é `AMD RX 6600 XT`

#### Scenario: Nome ausente

- **WHEN** o provedor de GPU não obtém um nome
- **THEN** `gpu.name` é `""` e os demais campos do schema continuam publicados
