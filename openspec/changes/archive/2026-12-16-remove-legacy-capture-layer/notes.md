# Notes

## 5.1
- Desvio: `make build` falhou no alvo 32-bit C++ de `daemon-frame-capture/` (`g++ -fPIC -shared -m32`) por ausência de `bits/c++config.h` (`libstdc++` multilib 32-bit) no ambiente do container; como `daemon-frame-capture/` está fora do escopo desta change, a verificação foi aceita pelo usuário com `pytest tests` (`211 passed`), `make firmware-esp32-2432s028-build` (`exit_code=0`) e `openspec validate --all --strict` (`8 passed`).
