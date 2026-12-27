## 1. Workflow

- [x] 1.1 Criar `.github/workflows/ci.yml` com a matriz do daemon em Ubuntu e Windows.
- [x] 1.2 Compilar `daemon-frame-capture` (64 e 32 bits) só no Ubuntu, com gcc multilib e `libvulkan-dev`.
- [x] 1.3 Compilar o firmware `esp32dev` só no Ubuntu, com cache do PlatformIO.

## 2. Verificação

- [x] 2.1 O arquivo YAML do workflow abre sem erro de sintaxe.
- [ ] 2.2 O primeiro push do branch confirma os três jobs verdes no GitHub Actions. Isso depende do remoto e não roda da máquina local.
