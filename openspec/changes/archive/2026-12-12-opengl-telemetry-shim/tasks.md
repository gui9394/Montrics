# Tasks

## 1. Shim OpenGL

- [x] 1.1 Criar `vulkan_layer/gl_montrics_shim.c` com o núcleo de medição copiado da camada Vulkan (janela de 1 s, descarte por gap acima de 250 ms, 1% low por ordenação dos maiores frametimes, formatação decimal independente de locale, envio UDP para `127.0.0.1:9881` ou `MONTRICS_LAYER_PORT`, gate `MONTRICS_GL_ENABLE=1`, log em `~/montrics_gl.log` apenas com `MONTRICS_GL_DEBUG=1` e fora do caminho de swap). Verificação: `make -C vulkan_layer montrics_gl.so` compila sem warnings com `-Wall`.
- [x] 1.2 Adicionar os hooks de troca de buffers GLX e EGL (`glXSwapBuffers`, `glXSwapBuffersWithDamageKHR/EXT`, `eglSwapBuffers`, `eglSwapBuffersWithDamageKHR/EXT`), resolvendo o próximo símbolo da cadeia e protegendo a janela com mutex. Verificação: `nm -D --defined-only vulkan_layer/montrics_gl.so` lista os quatro símbolos de swap, e o log de debug registra a instalação de cada hook ao iniciar um jogo OpenGL.
- [x] 1.3 Adicionar o hook `SDL_GL_SwapWindow` e manter os resolvedores `glXGetProcAddress`/`glXGetProcAddressARB`/`eglGetProcAddress` para chamadas diretas; não interpor `dlsym` (ele quebra a cadeia do Steam runtime). Verificação: `nm -D --defined-only vulkan_layer/montrics_gl.so` lista `SDL_GL_SwapWindow`, os swaps GLX/EGL e os resolvedores, e não lista `dlsym`; o TowerFall inicia com o shim e emite pacotes.
- [x] 1.4 Adicionar os alvos de 32 bits ao `vulkan_layer/Makefile` (`montrics_gl.so` e `montrics_gl_32.so`), espelhando o alvo de 32 bits da camada Vulkan. Verificação: `make -C vulkan_layer clean all` gera as duas bibliotecas e `file` confirma ELF de 64 e de 32 bits.

## 2. Wrapper, instalação e documentação

- [x] 2.1 Criar `vulkan_layer/montrics-gl`: prepende `$HOME/.local/lib/montrics/$LIB/libmontrics_gl.so` ao `LD_PRELOAD` preservando o valor existente (idempotente), exporta `MONTRICS_GL_ENABLE=1` e faz `exec "$@"`. Verificação: `sh -n vulkan_layer/montrics-gl` passa e, com `LD_PRELOAD=/tmp/anterior.so`, `montrics-gl env` mostra o shim antes do valor anterior e `MONTRICS_GL_ENABLE=1`.
- [x] 2.2 Atualizar `vulkan_layer/install.sh` para instalar `montrics_gl*.so` no layout `~/.local/lib/montrics/lib/{x86_64-linux-gnu,i386-linux-gnu}/` e o wrapper em `~/.local/bin/montrics-gl`, no host e no app dir do Steam Flatpak, imprimindo a launch option por jogo; manter os alvos `install`/`install-system` do `Makefile` coerentes com essa instalação. Verificação: `install.sh --install-only` cria os arquivos nos dois destinos e imprime a launch option com o caminho absoluto do wrapper.
- [x] 2.3 Documentar no `README.md` a launch option (`/<home>/.local/bin/montrics-gl %command%`), as variáveis `MONTRICS_GL_ENABLE`, `MONTRICS_GL_DEBUG` e `MONTRICS_LAYER_PORT`, e a cobertura de 32 e 64 bits. Verificação: os caminhos e comandos documentados correspondem ao que `install.sh` instala e imprime.

## 3. Aceite e regressão

- [x] 3.1 Teste de aceite no TowerFall: com o daemon rodando e a launch option configurada, confirmar pacotes UDP a aproximadamente 1 Hz com `fps_out` e `ft_out` coerentes, `fps_app = fps_out` e `fg_active = false`, e que alt-tab/pause acima de 250 ms não gera ponto de 0 fps. Verificação: captura UDP em 9882 mostrou 59–61 FPS / 16,98–17,06 ms antes da pausa e, após `SIGSTOP` de 2 s, o primeiro pacote pós-gap veio com 180 FPS / 5,64 ms — sem `fps_out = 0` e sem frametime do gap; a janela reiniciou como esperado.
- [x] 3.2 Regressão Vulkan: CS2 com a camada Vulkan continua emitindo telemetria, e sem jogo em execução `_status.frame` permanece `false`. Verificação: `vulkan_layer/vk_montrics_layer.c` não foi alterado, `make vulkan-layer-build` compilou a camada 64/32 e `pytest tests/test_vulkan_layer.py` passou (13 testes); a camada continua publicando em 9881.
- [x] 3.3 Confirmar o opt-in e o caminho sem I/O: com o shim pré-carregado sem `MONTRICS_GL_ENABLE=1` nenhum pacote é emitido, e sem `MONTRICS_GL_DEBUG=1` nenhum arquivo de log é criado. Verificação: com o shim pré-carregado e `MONTRICS_GL_ENABLE`/`MONTRICS_GL_DEBUG` removidos pelo wrapper, o TowerFall rodou e a captura em 9882 ficou com 0 pacotes; `~/montrics_gl.log` não foi criado.
- [x] 3.4 Rodar `poetry -C service run pytest tests/test_vulkan_layer.py -q` para confirmar que o contrato do provedor de frames continua intacto (nenhuma mudança Python neste corte). Verificação: suíte verde.
- [x] 3.5 Validar o caminho de 32 bits: com um binário de 32 bits disponível no host, confirmar que o shim de 32 bits é carregado sem erro de classe ELF; se não houver binário de 32 bits, registrar a pendência. Verificação: preload do caminho `i386-linux-gnu` em um processo de 32 bits sem mensagem de erro do carregador, ou a pendência registrada.

## Workflow follow-up

- Arquivar a change depois que a revisão do projeto for satisfeita.
- Verificar o resultado arquivado (spec `opengl-telemetry-shim` criada e `openspec validate` sem erros).
