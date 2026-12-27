"""Sobe o PresentMon e reenvia para 127.0.0.1:9881 os quadros da origem do FPS.

A origem é o processo da janela em foco; sem ele, o de mais quadros.

Uso: ``python -m montrics_daemon.frame_bridge --presentmon C:\\Tools\\PresentMon.exe``
``MONTRICS_PRESENTMON`` e ``MONTRICS_FRAME_PROCESS`` substituem os argumentos.
"""

import argparse
import ctypes
import os
import socket
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes

from .presentmon import PresentMonBridge, format_datagram, iter_presentmon_lines, presentmon_command
from .selection import Foreground, SourceSelector

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def query_performance_frequency() -> int:
    if os.name != "nt":
        return 10_000_000
    freq = ctypes.c_longlong()
    if not ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(freq)):
        return 10_000_000
    return int(freq.value) or 10_000_000


def foreground_probe() -> Foreground:
    """Devolve ``(pid, executável)`` da janela em primeiro plano, ou None."""
    if os.name != "nt":
        return lambda: None
    user32 = ctypes.WinDLL("user32")
    kernel32 = ctypes.WinDLL("kernel32")
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    names: dict[int, str] = {}

    def image_name(pid: int) -> str:
        handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ""
        try:
            buffer = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(buffer))
            if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
                return ""
            return buffer.value.rsplit("\\", 1)[-1].lower()
        finally:
            kernel32.CloseHandle(handle)

    def probe():
        window = user32.GetForegroundWindow()
        if not window:
            return None
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
        if not pid.value:
            return None
        if pid.value not in names:
            names.clear()
            names[pid.value] = image_name(pid.value)
        return pid.value, names[pid.value]

    return probe


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PresentMon para o UDP de quadros do Montrics")
    parser.add_argument(
        "--presentmon",
        default=os.environ.get("MONTRICS_PRESENTMON", "PresentMon.exe"),
    )
    parser.add_argument(
        "--process-name",
        default=os.environ.get("MONTRICS_FRAME_PROCESS"),
        help="Só este executável. Sem isso, o shell do Windows fica de fora.",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9881)
    parser.add_argument(
        "--stop-existing",
        action="store_true",
        help="Encerra a sessão PresentMon anterior antes de abrir outra.",
    )
    args = parser.parse_args(argv)

    command = presentmon_command(args.presentmon, stop_existing=args.stop_existing)
    try:
        proc = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=open(
                os.path.join(tempfile.gettempdir(), "montrics-presentmon.log"),
                "wb",
            ),
        )
    except OSError as exc:
        print(f"PresentMon não iniciou ({args.presentmon}): {exc}", file=sys.stderr)
        return 1

    bridge = PresentMonBridge(
        process_name=args.process_name,
        qpc_frequency=query_performance_frequency(),
    )
    selector = SourceSelector(foreground_probe())
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        assert proc.stdout is not None
        reported = 0.0
        for line in iter_presentmon_lines(proc.stdout):
            frame = bridge.feed_line(line)
            if frame is None:
                continue
            wanted = selector.accept(frame["pid"], bridge.application(frame["pid"]), frame["t_ns"])
            if time.monotonic() - reported >= 1.0:
                reported = time.monotonic()
                print(f"{time.strftime('%H:%M:%S')} {selector.status()}", file=sys.stderr, flush=True)
            if not wanted:
                continue
            sock.sendto(format_datagram(frame), (args.host, args.port))
    finally:
        sock.close()
        proc.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
