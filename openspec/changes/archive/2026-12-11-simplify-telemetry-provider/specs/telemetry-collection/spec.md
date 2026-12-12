# Spec Delta

## ADDED Requirements

### Requirement: Registro explícito de fallback na construção de providers

Quando um builder não conseguir instanciar um provedor adequado para a plataforma ou o fabricante, ele SHALL registrar uma linha de log com o `id` do monitor, o motivo e o provedor nulo resultante, sem interromper o daemon nem os demais monitores. Ausência de suporte do ambiente SHALL usar `WARNING`; configuração inválida SHALL usar `ERROR`.

#### Scenario: Plataforma sem implementação

- **WHEN** o daemon inicia em um SO sem implementação de provedor para `cpu`, `memory`, `network` ou `gpu`
- **THEN** cada monitor afetado registra um `WARNING` citando o id e a plataforma, publica o schema canônico zerado e reporta indisponibilidade, mantendo o daemon ativo

#### Scenario: Dois monitores do mesmo tipo

- **WHEN** dois monitores declarados no mesmo tipo caem no fallback por falta de suporte do ambiente
- **THEN** cada um produz sua própria linha de log com o seu id, permitindo distinguir qual monitor foi degradado

#### Scenario: Exceção inesperada não é mascarada

- **WHEN** um builder falha por um erro inesperado, que não seja ausência de suporte nem configuração inválida
- **THEN** o erro é registrado com `ERROR` e rastro completo e propagado, sem ser substituído por provedor nulo

### Requirement: gpu_id inválido usa provedor nulo

Quando `gpu_id` tiver formato inválido ou não corresponder a um dispositivo PCI existente, a construção do monitor `gpu` SHALL registrar `ERROR` identificando o `gpu_id`, usar o provedor nulo com o schema canônico zerado e manter o daemon e os demais monitores ativos.

#### Scenario: PCI ID inexistente

- **WHEN** `config.yml` declara `gpu_id: "0000:99:00.0"` e esse endereço não existe em `/sys/bus/pci/devices`
- **THEN** o monitor `gpu` registra `ERROR` citando o `gpu_id`, publica `use`, `clock`, `temp`, `vram_use` e `vram_shared` em `0` e reporta indisponibilidade, sem interromper o daemon

## MODIFIED Requirements

### Requirement: Ciclo de vida do ComponentMonitor

O `ComponentMonitor` SHALL abrir o provedor via `open()` no `start()`, iniciar uma thread daemon `ComponentMonitor[<id>]` consumindo `read()` e, no `stop()`, sinalizar encerramento, chamar `close()` para desbloquear I/O e aguardar o término da thread via `join()`.

#### Scenario: ComponentMonitor gerencia thread e ciclo de vida do provedor

- **WHEN** `ComponentMonitor.start()` e `ComponentMonitor.stop()` são chamados
- **THEN** o slot abre o provedor, inicia a thread daemon `ComponentMonitor[<id>]`, consome `read()` no laço, e ao parar sinaliza encerramento, chama `close()` e aguarda o `join()`

### Requirement: Fabricante de GPU sem implementação

Quando o arquivo `vendor` do dispositivo não corresponder a uma implementação registrada, a construção do monitor `gpu` SHALL registrar `WARNING` identificando o fabricante e o `gpu_id`, usar o provedor nulo com o schema canônico zerado e manter o daemon ativo.

#### Scenario: GPU NVIDIA sem implementação

- **WHEN** `gpu_id` aponta para um dispositivo com `vendor` `0x10de` e não há implementação NVIDIA registrada
- **THEN** o monitor `gpu` registra `WARNING` citando vendor e `gpu_id`, publica o payload canônico zerado com indisponibilidade e o daemon continua servindo os demais monitores

## REMOVED Requirements

### Requirement: gpu_id inválido falha na construção

**Reason**: Um serviço de sistema não deve morrer por configuração de um único monitor; a falha de construção passou a degradar com log.

**Migration**: Use o comportamento de `gpu_id inválido usa provedor nulo`; `ValueError` deixa de ser levantado nesse caso e o monitor reporta indisponibilidade.
