"""Leitura pontual de contadores PDH em inglês. Fora do Windows devolve vazio."""

import ctypes
import os
import re
from ctypes import wintypes

_INSTANCE_RE = re.compile(r"\((.*)\)\\[^\\]*$")


def counter_instance(path: str) -> str:
    """Nome entre parênteses. O PDH prefixa ``\\\\computador\\`` no caminho."""

    match = _INSTANCE_RE.search(path)
    return match.group(1) if match else path
_PDH_MORE_DATA = 0x800007D2
_PDH_FMT_LARGE = 0x00000400


class _PdhFmt(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("largeValue", ctypes.c_longlong)]


def _bind(pdh) -> None:
    pdh.PdhExpandWildCardPathW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
        wintypes.DWORD,
    ]
    pdh.PdhExpandWildCardPathW.restype = wintypes.DWORD
    pdh.PdhOpenQueryW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    ]
    pdh.PdhOpenQueryW.restype = wintypes.DWORD
    pdh.PdhAddEnglishCounterW.argtypes = [
        wintypes.HANDLE,
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.HANDLE),
    ]
    pdh.PdhAddEnglishCounterW.restype = wintypes.DWORD
    pdh.PdhCollectQueryData.argtypes = [wintypes.HANDLE]
    pdh.PdhCollectQueryData.restype = wintypes.DWORD
    pdh.PdhGetFormattedCounterValue.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        ctypes.POINTER(_PdhFmt),
    ]
    pdh.PdhGetFormattedCounterValue.restype = wintypes.DWORD
    pdh.PdhCloseQuery.argtypes = [wintypes.HANDLE]
    pdh.PdhCloseQuery.restype = wintypes.DWORD


def _expand(pdh, path: str) -> list[str]:
    needed = wintypes.DWORD(0)
    status = pdh.PdhExpandWildCardPathW(None, path, None, ctypes.byref(needed), 0)
    if status not in (0, _PDH_MORE_DATA) or needed.value <= 1:
        return []
    buf = ctypes.create_unicode_buffer(needed.value)
    status = pdh.PdhExpandWildCardPathW(None, path, buf, ctypes.byref(needed), 0)
    if status != 0:
        return []
    raw = ctypes.wstring_at(ctypes.addressof(buf), needed.value)
    return [part for part in raw.split("\x00") if part]


def sample_counter(wildcard: str) -> list[tuple[str, int]]:
    """Devolve ``(instância, valor)`` de um caminho com ``(*)``. Lista vazia se faltar."""

    if os.name != "nt":
        return []
    try:
        pdh = ctypes.WinDLL("pdh", use_last_error=True)
        _bind(pdh)
        paths = _expand(pdh, wildcard)
        if not paths:
            return []
        query = wintypes.HANDLE()
        if pdh.PdhOpenQueryW(None, 0, ctypes.byref(query)) != 0:
            return []
        handles: list[tuple[str, wintypes.HANDLE]] = []
        try:
            for path in paths:
                handle = wintypes.HANDLE()
                if pdh.PdhAddEnglishCounterW(query, path, 0, ctypes.byref(handle)) == 0:
                    handles.append((path, handle))
            if not handles:
                return []
            pdh.PdhCollectQueryData(query)
            pdh.PdhCollectQueryData(query)
            samples: list[tuple[str, int]] = []
            for path, handle in handles:
                value = _PdhFmt()
                if pdh.PdhGetFormattedCounterValue(
                    handle, _PDH_FMT_LARGE, None, ctypes.byref(value)
                ) != 0:
                    continue
                samples.append((counter_instance(path), int(value.largeValue)))
            return samples
        finally:
            pdh.PdhCloseQuery(query)
    except OSError:
        return []
