"""Agregação pura de datagramas de quadros (UDP ``{pid, seq, t_ns}``).

Este módulo não conhece socket nem relógio local: recebe datagramas já
lidos, valida o contrato de uma linha e mantém, por ``pid``, o último
``(seq, t_ns)`` e as amostras individuais ``(t_ns, ft_ms)`` aparadas na
janela ``window_ms``. Sobre esse estado, :meth:`FrameAggregator.selected_pid`
escolhe a origem (task 5.2) e :meth:`FrameAggregator.sample` calcula o
``FrameTelemetry`` publicado, ancorado no último ``t_ns`` do ``pid``
selecionado (D5/D6).

Contrato (ver ``daemon-frame-capture/README.md`` e design D4/D6/D7):
um datagrama é um JSON de uma linha com exatamente as chaves ``pid``,
``seq`` e ``t_ns``, inteiros não negativos. O frametime de um quadro é
``t_ns[i] - t_ns[i-1]`` do mesmo ``pid``, aceito somente quando
``seq == seq_anterior + 1`` e ``0 < delta <= 250 ms``; um delta descartado
(seq pulado ou delta acima de 250 ms) reinicia a linha de base no quadro
corrente sem virar amostra, enquanto quadro duplicado ou fora de ordem
(``seq`` repetido/menor, ou ``t_ns`` menor ou igual ao último aceito) é
ignorado preservando a linha de base anterior.
"""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Optional

from .core import FrameTelemetry

__all__ = [
    "MAX_FRAME_DELTA_NS",
    "FrameAggregator",
    "PidFrameState",
    "one_percent_low_fps",
    "parse_datagram",
]

_NS_PER_MS = 1_000_000
#: Maior delta (ns) que ainda vira amostra de frametime: 250 ms (D6).
MAX_FRAME_DELTA_NS = 250 * _NS_PER_MS

_REQUIRED_KEYS = frozenset({"pid", "seq", "t_ns"})


def one_percent_low_fps(frametimes_ms: Iterable[float]) -> int:
    """1% low pela fórmula do MangoHud stable (D6).

    Ordena os frametimes de forma decrescente e devolve
    ``int(1000 / sorted[idx])`` com ``idx = floor(0.01 * N) - 1``.
    Devolve ``0`` (sem sentinela ``-1``) quando ``N < 100`` — índice
    inválido — ou quando não há amostras.
    """
    values = list(frametimes_ms)
    n = len(values)
    if n < 100:
        return 0
    values.sort(reverse=True)
    idx = n // 100 - 1  # floor(0.01 * N) - 1, em aritmética inteira
    return int(1000 / values[idx])


def _object_without_duplicates(pairs: list) -> dict:
    obj: dict = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate key: {key!r}")
        obj[key] = value
    return obj


def parse_datagram(raw: bytes) -> Optional[tuple[int, int, int]]:
    """Valida um datagrama bruto e devolve ``(pid, seq, t_ns)`` ou ``None``.

    Aceita apenas JSON de uma linha (objeto) com exatamente as chaves
    ``pid``, ``seq`` e ``t_ns`` e valores inteiros não negativos.
    Rejeita (``None``) JSON inválido, chave ausente/duplicada/extra —
    inclusive o payload canônico de sete chaves da camada antiga —,
    tipo errado (float, str, ``null``), ``bool`` e valor negativo.
    """
    if not isinstance(raw, (bytes, bytearray)):
        return None
    try:
        text = bytes(raw).decode("utf-8")
    except UnicodeDecodeError:
        return None
    text = text.strip()
    if not text or "\n" in text or "\r" in text:
        return None
    try:
        payload = json.loads(text, object_pairs_hook=_object_without_duplicates)
    except ValueError:
        return None
    if not isinstance(payload, dict) or set(payload) != _REQUIRED_KEYS:
        return None
    values: list[int] = []
    for key in ("pid", "seq", "t_ns"):
        value = payload[key]
        # type() is int exclui bool (subclasse) e qualquer outro tipo.
        if type(value) is not int or value < 0:
            return None
        values.append(value)
    return values[0], values[1], values[2]


@dataclass
class PidFrameState:
    """Linha de base e amostras de um ``pid`` (exposto para a task 5.2)."""

    last_seq: int
    last_t_ns: int
    samples: deque[tuple[int, float]] = field(default_factory=deque)


class FrameAggregator:
    """Estado de quadros por ``pid`` com amostras aparadas em ``window_ms``.

    Args:
        window_ms: janela (ms) de retenção das amostras e de expiração
            de ``pid`` inativo; padrão 10 s (D6/D7).
        fps_window_ms: janela (ms) do FPS corrente (padrão 1 s); usada
            na seleção de origem e no cálculo de ``fps_out`` (D6/5.2).
            Não afeta a retenção das amostras, que é ``window_ms``.
        pid: quando fixado, apenas esse processo é considerado e
            datagramas de outros ``pid`` são ignorados (D5/seleção 5.2).
    """

    def __init__(
        self,
        window_ms: int = 10_000,
        *,
        fps_window_ms: int = 1_000,
        pid: Optional[int] = None,
    ) -> None:
        for name, value in (("window_ms", window_ms), ("fps_window_ms", fps_window_ms)):
            if type(value) is not int or value <= 0:
                raise ValueError(f"{name} must be a positive int")
        if pid is not None and (type(pid) is not int or pid < 0):
            raise ValueError("pid must be a non-negative int or None")
        self.window_ms = window_ms
        self.fps_window_ms = fps_window_ms
        self.pid = pid
        self._window_ns = window_ms * _NS_PER_MS
        self._states: dict[int, PidFrameState] = {}

    # --- alimentação -------------------------------------------------

    def add(self, pid: int, seq: int, t_ns: int) -> Optional[float]:
        """Registra um quadro; devolve o frametime (ms) ou ``None``.

        ``None`` quando o quadro não gera amostra: primeiro quadro do
        ``pid``, duplicado/fora de ordem (linha de base preservada),
        ``seq`` pulado ou delta acima de 250 ms (linha de base reiniciada
        no quadro corrente) e entrada inválida ou de outro ``pid`` fixado.
        """
        if (
            type(pid) is not int
            or type(seq) is not int
            or type(t_ns) is not int
            or pid < 0
            or seq < 0
            or t_ns < 0
        ):
            return None
        if self.pid is not None and pid != self.pid:
            return None

        # Estado de pid sem datagramas há mais de window_ms é descartado;
        # usa o t_ns corrente como "now" da própria stream (D5/D7).
        self.prune(t_ns, skip_pid=pid)

        state = self._states.get(pid)
        if state is None:
            self._states[pid] = PidFrameState(last_seq=seq, last_t_ns=t_ns)
            return None

        if seq <= state.last_seq or t_ns <= state.last_t_ns:
            # Duplicado ou fora de ordem: ignora e preserva a linha de base.
            return None

        delta_ns = t_ns - state.last_t_ns
        accepted = seq == state.last_seq + 1 and delta_ns <= MAX_FRAME_DELTA_NS

        state.last_seq = seq
        state.last_t_ns = t_ns
        self._trim(state, t_ns)
        if not accepted:
            # Seq pulado ou delta > 250 ms: nova linha de base, sem amostra.
            return None
        ft_ms = delta_ns / _NS_PER_MS
        state.samples.append((t_ns, ft_ms))
        return ft_ms

    def add_datagram(self, frame: tuple[int, int, int]) -> Optional[float]:
        """Como :meth:`add`, a partir da tupla de :func:`parse_datagram`."""
        pid, seq, t_ns = frame
        return self.add(pid, seq, t_ns)

    def feed(self, raw: bytes) -> Optional[float]:
        """Como :meth:`add` a partir do datagrama bruto; inválido é ignorado."""
        frame = parse_datagram(raw)
        if frame is None:
            return None
        return self.add_datagram(frame)

    # --- manutenção e acesso (para a task 5.2) ------------------------

    def _trim(self, state: PidFrameState, now_t_ns: int) -> None:
        cutoff = now_t_ns - self._window_ns
        samples = state.samples
        while samples and samples[0][0] < cutoff:
            samples.popleft()

    def prune(self, now_t_ns: int, *, skip_pid: Optional[int] = None) -> None:
        """Descarta ``pid`` inativo há mais de ``window_ms`` em relação a ``now_t_ns``.

        Também apara as amostras dos estados restantes à janela encerrada
        em ``now_t_ns``. ``skip_pid`` preserva o ``pid`` corrente antes de
        ele ser (re)criado por :meth:`add`.
        """
        if type(now_t_ns) is not int:
            return
        cutoff = now_t_ns - self._window_ns
        for pid, state in list(self._states.items()):
            if pid == skip_pid:
                continue
            if state.last_t_ns < cutoff:
                del self._states[pid]
            else:
                self._trim(state, now_t_ns)

    def get_state(self, pid: int) -> Optional[PidFrameState]:
        """Estado vivo do ``pid`` (último seq/t_ns e amostras), ou ``None``."""
        state = self._states.get(pid)
        if state is not None:
            self._trim(state, state.last_t_ns)
        return state

    def samples(self, pid: int) -> tuple[tuple[int, float], ...]:
        """Amostras ``(t_ns, ft_ms)`` do ``pid`` dentro de ``window_ms``."""
        state = self.get_state(pid)
        return tuple(state.samples) if state is not None else ()

    def pids(self) -> tuple[int, ...]:
        return tuple(self._states)

    def __contains__(self, pid: object) -> bool:
        return pid in self._states

    def __len__(self) -> int:
        return len(self._states)

    # --- seleção de origem e cálculo (task 5.2) -----------------------

    def selected_pid(self) -> Optional[int]:
        """``pid`` de origem da próxima amostra, ou ``None``.

        Com ``pid`` fixado na configuração, devolve esse ``pid`` quando
        há estado vivo dele (datagramas de outros ``pid`` nem entram em
        :meth:`add`). Sem filtro, devolve o ``pid`` de maior último
        ``t_ns`` entre os que receberam datagramas dentro de
        ``fps_window_ms`` em relação ao maior ``t_ns`` visto em qualquer
        ``pid``; ``pid`` fora dessa janela (stale) nunca é selecionado.
        Empate de ``t_ns`` resolve pelo menor ``pid``, para determinismo.
        """
        if self.pid is not None:
            return self.pid if self.pid in self._states else None
        if not self._states:
            return None
        global_max_t_ns = max(state.last_t_ns for state in self._states.values())
        # Estado sem datagramas há mais de window_ms em relação ao
        # stream mais recente é descartado (D7), como no prune de add().
        self.prune(global_max_t_ns)
        if not self._states:
            return None
        global_max_t_ns = max(state.last_t_ns for state in self._states.values())
        cutoff = global_max_t_ns - self.fps_window_ms * _NS_PER_MS
        best: Optional[int] = None
        for pid in sorted(self._states):
            state = self._states[pid]
            if state.last_t_ns < cutoff:
                continue
            if best is None or state.last_t_ns > self._states[best].last_t_ns:
                best = pid
        return best

    # Nome alternativo: mesma seleção, sem novo estado.
    select_pid = selected_pid

    def sample(self) -> Optional[FrameTelemetry]:
        """Calcula o ``FrameTelemetry`` corrente do ``pid`` selecionado.

        Âncora ``now`` é o último ``t_ns`` do ``pid`` selecionado (D5):
        ``fps_out = int(1000 * N / soma_ms + 0.5)`` e ``ft_out`` (duas
        casas) sobre as amostras em ``[now - fps_window_ms, now]``;
        ``fps_out_min`` é :func:`one_percent_low_fps` sobre as amostras
        em ``[now - window_ms, now]`` (``0`` com ``N < 100`` ou janela
        vazia). Devolve ``None`` sem ``pid`` selecionado ou quando a
        janela de FPS não tem amostra. Sem Frame Generation:
        ``fps_app = fps_out``, ``fps_app_min = fps_out_min``,
        ``ft_app = ft_out`` e ``fg_active = False``.
        """
        pid = self.selected_pid()
        if pid is None:
            return None
        state = self._states.get(pid)
        if state is None:
            return None
        now = state.last_t_ns
        self._trim(state, now)
        fps_cutoff = now - self.fps_window_ms * _NS_PER_MS
        fps_samples = [ft for t_ns, ft in state.samples if t_ns >= fps_cutoff]
        if not fps_samples:
            return None
        total_ms = sum(fps_samples)
        if total_ms <= 0:
            return None
        fps_out = int(1000 * len(fps_samples) / total_ms + 0.5)
        ft_out = round(fps_samples[-1], 2)
        fps_out_min = one_percent_low_fps(ft for _t, ft in state.samples)
        return FrameTelemetry(
            fps_app=fps_out,
            fps_app_min=fps_out_min,
            ft_app=ft_out,
            fps_out=fps_out,
            fps_out_min=fps_out_min,
            ft_out=ft_out,
            fg_active=False,
        )
