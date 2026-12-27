"""Nome comercial de CPU e GPU, curto o bastante para o rótulo do firmware."""

import logging
import re

logger = logging.getLogger("montrics_daemon.hardware_monitor.names")

# Até 20 caracteres o rótulo de 14 px do layout 320x240 não alcança a coluna do clock.
NAME_LIMIT = 20

_SUFFIX_RE = re.compile(r"\s+(?:\d+-Core Processor|with Radeon(?: [\w]+)? Graphics)\b")
# Palavras de marca que saem, nesta ordem, só enquanto o nome não couber.
_OPTIONAL_WORDS = (
    r"^\d+(?:st|nd|rd|th) Gen ",
    r"GeForce ",
    r"Radeon ",
    r"(?<=Intel )Core ",
    r"^NVIDIA ",
    r"Ryzen (?=Threadripper)",
)


def clean_hardware_name(raw: str, limit: int = NAME_LIMIT) -> str:
    """Tira marca registrada e o sufixo de clock. O que passa cabe no rótulo do display."""
    text = str(raw or "").replace("\x00", " ")
    for token in ("(R)", "(TM)", "(tm)"):
        text = text.replace(token, "")
    if " @" in text:
        text = text.split(" @", 1)[0]
    text = _SUFFIX_RE.sub("", text)
    text = " ".join(text.replace(" CPU", " ").split())
    for pattern in _OPTIONAL_WORDS:
        if len(text) <= limit:
            break
        text = re.sub(pattern, "", text)
    if len(text) > limit:
        text = text[:limit].rstrip()
    return text


def _windows_cpu_name() -> str:
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE,
        r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
    ) as key:
        value, _kind = winreg.QueryValueEx(key, "ProcessorNameString")
    return str(value)


def _linux_cpu_name() -> str:
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1]
    except OSError:
        return ""
    return ""


_cached_cpu_name: str | None = None


def read_cpu_name() -> str:
    """Nome do processador neste host. Vazio quando o sistema não informa."""
    global _cached_cpu_name
    if _cached_cpu_name is not None:
        return _cached_cpu_name
    from .platform import host_os

    found = ""
    try:
        host = host_os()
        if host == "windows":
            found = clean_hardware_name(_windows_cpu_name())
        elif host == "linux":
            found = clean_hardware_name(_linux_cpu_name())
    except Exception:
        logger.debug("CPU model name unavailable", exc_info=True)
        found = ""
    _cached_cpu_name = found
    return found
