# Spec Delta

## MODIFIED Requirements

### Requirement: Emissão de um datagrama por quadro apresentado

A camada SHALL emitir exatamente um datagrama UDP para `127.0.0.1` na porta configurada (padrão `9881`) a cada troca de buffer GLX/EGL interceptada — incluindo as variantes EGL com damage `eglSwapBuffersWithDamageKHR` e `eglSwapBuffersWithDamageEXT` — e a cada `vkQueuePresentKHR` interceptado, sem agrupar quadros em janelas e sem acumular lotes.

#### Scenario: Quadro apresentado por GLX

- **WHEN** um processo OpenGL chama `glXSwapBuffers` com a camada ativa
- **THEN** a camada envia um datagrama para `127.0.0.1:9881` antes de retornar da troca

#### Scenario: Quadro apresentado por EGL

- **WHEN** um processo OpenGL chama `eglSwapBuffers` com a camada ativa
- **THEN** a camada envia um datagrama para `127.0.0.1:9881` antes de retornar da troca

#### Scenario: Quadro apresentado por EGL com damage KHR

- **WHEN** um processo chama `eglSwapBuffersWithDamageKHR` com a camada ativa
- **THEN** a camada envia exatamente um datagrama para `127.0.0.1:9881` antes de retornar da troca, com o mesmo payload `{pid, seq, t_ns}` das demais trocas

#### Scenario: Quadro apresentado por EGL com damage EXT

- **WHEN** um processo chama `eglSwapBuffersWithDamageEXT` com a camada ativa
- **THEN** a camada envia exatamente um datagrama para `127.0.0.1:9881` antes de retornar da troca, com o mesmo payload `{pid, seq, t_ns}` das demais trocas

#### Scenario: Quadro apresentado por Vulkan

- **WHEN** um processo Vulkan chama `vkQueuePresentKHR` com a camada ativa
- **THEN** a camada envia um datagrama para `127.0.0.1:9881` e repassa o present para a próxima camada da cadeia

#### Scenario: Processo que não apresenta quadros

- **WHEN** um processo carrega a camada mas nunca executa troca de buffer nem present
- **THEN** nenhum datagrama é enviado

### Requirement: Cobertura das trocas de buffer e dos resolvedores de símbolo

A camada SHALL interceptar `glXSwapBuffers`, `glXSwapBuffersMscOML`, `eglSwapBuffers`, `eglSwapBuffersWithDamageKHR`, `eglSwapBuffersWithDamageEXT` e os resolvedores `glXGetProcAddress`, `glXGetProcAddressARB` e `eglGetProcAddress`, de modo que aplicações que obtêm a troca por `dlsym` ou por `GetProcAddress` também sejam capturadas.

#### Scenario: Troca resolvida por dlsym

- **WHEN** uma aplicação resolve `glXSwapBuffers` via `dlsym` e a chama a cada quadro
- **THEN** a camada registra um datagrama por troca

#### Scenario: Variante com MSC

- **WHEN** uma aplicação chama `glXSwapBuffersMscOML` a cada quadro
- **THEN** a camada registra exatamente um datagrama por chamada, sem contar duas vezes a troca

#### Scenario: Troca resolvida por GetProcAddress

- **WHEN** uma aplicação resolve `eglSwapBuffers` por `eglGetProcAddress` e a chama a cada quadro
- **THEN** a camada registra um datagrama por troca

#### Scenario: Damage swap resolvido por eglGetProcAddress

- **WHEN** uma aplicação resolve `eglSwapBuffersWithDamageKHR` ou `eglSwapBuffersWithDamageEXT` por `eglGetProcAddress` e a chama a cada quadro
- **THEN** a camada devolve o próprio hook na resolução e registra exatamente um datagrama por chamada, com os retângulos de damage repassados intactos à função real

## ADDED Requirements

### Requirement: Encaminhamento seguro quando o entry point EGL real não é resolvido

Todo hook EGL SHALL encaminhar a chamada à função real resolvida; quando a função real não for encontrada, o hook SHALL retornar o valor de falha do entry point (`EGL_FALSE` para booleanos, `EGL_NO_DISPLAY`/`NULL` para handles) sem emitir datagrama e sem encerrar o processo hospedeiro.

#### Scenario: Biblioteca EGL ausente no processo

- **WHEN** um processo carrega a camada sem conseguir resolver a biblioteca EGL real e chama um hook EGL
- **THEN** o hook retorna o valor de falha do entry point, não emite datagrama e o processo continua em execução

#### Scenario: Swap com damage sem função real

- **WHEN** a função real `eglSwapBuffersWithDamageKHR` ou `eglSwapBuffersWithDamageEXT` não puder ser resolvida no processo
- **THEN** o hook retorna `EGL_FALSE` sem emitir datagrama e sem alterar os argumentos recebidos
