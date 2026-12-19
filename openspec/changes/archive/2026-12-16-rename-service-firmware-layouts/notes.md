# Notes

## 3.1
- Desvio: O comando `check` da task `3.1` usou `grep` sem âncora de fronteira (`firmware/ESP32-2432S028`, `firmware-esp32-2432s028`, `layout-preview`), causando falso positivo contra os novos nomes `device-firmware/...`, `device-firmware-esp32-2432s028-*` e `device-layout-preview*`. Validado no coordenador com âncora de fronteira `(^|[^[:alnum:]-])`, sem nenhuma referência legada remanescente.

## 4.1
- Desvio: O worker marcou `STATUS: failed` por encontrar `"layouts/default_320x240/layout.yml"` em `daemon/tests/test_serial_device.py` (teste negativo intencional de ausência de fallback legado) e `layouts/...` em `openspec/specs/dynamic-layout-engine/spec.md` (main spec só sincronizada no `/spec-archive`). O check (`make daemon-tests USE_CONTAINER=0`, `preview_layout.py`, `openspec validate --all --strict`) passou integralmente.

## 4.2
- Desvio: `make frame-capture-build` falhou nos alvos C++ 32-bit (`-m32`) por ausência de `bits/c++config.h` (headers multilib 32-bit ausentes no container; alvos 64-bit compilaram). Executado `make device-firmware-esp32-2432s028-build` isoladamente, que passou com `exit=0`.
