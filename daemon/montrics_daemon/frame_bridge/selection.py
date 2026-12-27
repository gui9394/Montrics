"""Escolhe de qual processo sai o FPS: o que está em foco ou o de mais quadros.

Sem chamadas ao Windows. Quem informa a janela em primeiro plano é o chamador,
como ``(pid, executável)`` ou ``None``.
"""

from collections import deque
from typing import Callable, Optional

Foreground = Callable[[], Optional[tuple[int, str]]]

WINDOW_NS = 1_000_000_000
# O daemon descarta intervalos acima de 250 ms: menos que isso não vira FPS.
MIN_FOCUS_FRAMES = 4
KEEP_RATIO = 0.9


class SourceSelector:
    def __init__(self, foreground: Foreground):
        self._foreground = foreground
        self._frames: dict[int, deque[int]] = {}
        self._names: dict[int, str] = {}
        self._now = 0
        self.source: Optional[int] = None
        self._window: Optional[tuple[int, str]] = None
        self._by_focus = False

    def accept(self, pid: int, name: str, t_ns: int) -> bool:
        """Registra o quadro e diz se ele é da origem atual."""
        self._now = max(self._now, t_ns)
        self._frames.setdefault(pid, deque()).append(t_ns)
        self._names[pid] = name.lower()
        self._expire()
        self.source = self._choose()
        return pid == self.source

    def status(self) -> str:
        """Uma linha com o foco, a origem e as taxas do último segundo."""
        if self.source is None:
            return "sem origem"
        window = self._window[1] if self._window else ""
        reason = "em foco" if self._by_focus else "mais FPS"
        others = sorted(
            (pid for pid in self._frames if pid != self.source),
            key=lambda pid: -len(self._frames[pid]),
        )[:3]
        line = (
            f"foco={window or '-'} | origem={self._names[self.source]} pid={self.source} "
            f"{len(self._frames[self.source])} q/s ({reason})"
        )
        if others:
            line += " | outros: " + ", ".join(f"{self._names[pid]} {len(self._frames[pid])}" for pid in others)
        return line

    def _expire(self) -> None:
        cutoff = self._now - WINDOW_NS
        for pid, frames in list(self._frames.items()):
            while frames and frames[0] <= cutoff:
                frames.popleft()
            if not frames:
                del self._frames[pid]
                del self._names[pid]

    def _focused(self) -> list[int]:
        window = self._window = self._foreground()
        if window is None:
            return []
        window_pid, window_name = window
        measurable = [pid for pid, frames in self._frames.items() if len(frames) >= MIN_FOCUS_FRAMES]
        if window_pid in measurable:
            return [window_pid]
        # Navegadores e apps Electron desenham num processo filho do mesmo executável.
        return [pid for pid in measurable if window_name and self._names[pid] == window_name.lower()]

    def _choose(self) -> Optional[int]:
        focused = self._focused()
        self._by_focus = bool(focused)
        candidates = focused or list(self._frames)
        if not candidates:
            return None
        best = max(candidates, key=lambda pid: (len(self._frames[pid]), -pid))
        if self.source in candidates and len(self._frames[self.source]) >= KEEP_RATIO * len(self._frames[best]):
            return self.source
        return best
