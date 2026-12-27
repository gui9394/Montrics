"""Identifica o host em que o daemon está executando."""

import sys


def host_os() -> str:
    """Retorna ``linux``, ``windows`` ou ``other`` a partir de ``sys.platform``."""
    if sys.platform.startswith("linux"):
        return "linux"
    if sys.platform == "win32":
        return "windows"
    return "other"
