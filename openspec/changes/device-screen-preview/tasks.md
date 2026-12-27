## 1. Nome do equipamento no pacote

- [x] 1.1 Publicar `cpu.name` e `gpu.name`, com no máximo 20 caracteres, a partir do host. Sem leitura, o campo fica vazio.
- [x] 1.2 Trocar os subtítulos de `device-layout/default_320x240/layout.yml` para `cpu.name` e `gpu.name`.

## 2. Display no console

- [x] 2.1 `python -m montrics_daemon.preview` redesenha o console com o pacote do config, escuta o UDP de quadros e inicia o PresentMon quando o executável existe. Sem PNG, sem janela e sem serial.
- [x] 2.2 Cobrir com pytest o nome limpo, o layout sem modelo fixo e uma escrita `--once`.
- [x] 2.3 Quando o Windows recusa a sessão do PresentMon, o console diz que falta administrador.

## 3. Linux

- [x] 3.1 Nome de GPU AMD sem `product_name` pela tabela `amdgpu.ids`, com `AMD GPU` como último recurso.
- [x] 3.2 Console no Linux sem PresentMon.
- [x] 3.3 Suíte no Ubuntu (WSL): 276 passed antes do encurtamento dos nomes.
