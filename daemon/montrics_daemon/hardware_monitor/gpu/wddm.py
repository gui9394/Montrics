"""VRAM compartilhada no Windows pelo contador WDDM, em MB.

A NVML não tem o equivalente do GTT. O Gerenciador de Tarefas mostra esse
uso em ``GPU Adapter Memory\\Shared Usage``.
"""

import os

_TOLERANCE_BYTES = 512 * 1024 * 1024


def shared_vram_mb(samples: list[tuple[int, int]], dedicated_used: int) -> int:
    """Escolhe o adaptador cujo uso dedicado está perto do valor da NVML.

    ``samples`` é uma lista de ``(dedicated_bytes, shared_bytes)``. Sem amostra
    dentro de 512 MB, devolve 0.
    """

    if dedicated_used <= 0 or not samples:
        return 0
    dedicated, shared = min(samples, key=lambda item: abs(item[0] - dedicated_used))
    if abs(dedicated - dedicated_used) > _TOLERANCE_BYTES:
        return 0
    if shared <= 0:
        return 0
    return int(round(shared / (1024**2)))


def query_adapter_memory() -> list[tuple[int, int]]:
    """``(dedicated_used_bytes, shared_used_bytes)`` por adaptador. Vazio fora do Windows."""

    if os.name != "nt":
        return []
    try:
        from ..win_pdh import sample_counter

        dedicated = dict(
            sample_counter(r"\GPU Adapter Memory(*)\Dedicated Usage")
        )
        shared = dict(sample_counter(r"\GPU Adapter Memory(*)\Shared Usage"))
    except OSError:
        return []
    return [(used, int(shared.get(name, 0))) for name, used in dedicated.items()]
