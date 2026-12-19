"""Provedor UDP de quadros crus ``{pid, seq, t_ns}`` (``frame_udp``).

Liga um socket UDP em ``127.0.0.1`` na porta configurada (padrão 9881,
sem ler variável de ambiente — a porta é a do parâmetro do monitor) e
converte o fluxo de datagramas em ``FrameTelemetry`` pelo
``FrameAggregator`` (``udp_frames.py``), que mantém o estado por ``pid``
e calcula FPS, frametime e 1% low ancorados na própria stream (D5/D6).

Leitura (D8): ``receive_telemetry()`` espera o primeiro datagrama com
``select`` limitado a 0,5 s — nunca um ``read()`` puramente
não-bloqueante, que giraria a thread do monitor à toa — e depois drena
todos os disponíveis com ``select`` de timeout zero, sem bloquear.
Datagramas fora do contrato são ignorados sem interromper o provedor.
A publicação é limitada a uma amostra a cada ``sample_interval_ms``
(padrão 500 ms), para não recalcular as janelas a cada datagrama.
"""

import logging
import select
import socket
import time
from typing import Optional

from .core import FrameProvider, FrameTelemetry
from .udp_frames import FrameAggregator, parse_datagram

logger = logging.getLogger("montrics_daemon.hardware_monitor.frame.frame_udp")

DEFAULT_FRAME_UDP_PORT = 9881

#: Espera máxima pelo primeiro datagrama de cada leitura (D8).
RECEIVE_TIMEOUT_S = 0.5

_BUFFER_SIZE = 2048


class FrameUdpProvider(FrameProvider):
    """
    Provider síncrono que escuta um socket UDP em 127.0.0.1 por datagramas
    de quadros crus e publica ``FrameTelemetry`` calculado no daemon.

    Não cria threads, locks nem timers internos: `open()` vincula o socket,
    `receive_telemetry()` faz a espera limitada + drenagem e `close()`
    libera o socket. Em falha de `bind`, registra `ERROR` identificando a
    porta e segue sem socket (`receive_telemetry()` devolve `None`).

    Args:
        port: porta UDP em 127.0.0.1 (padrão 9881).
        pid: processo emissor a considerar; `None` seleciona o `pid` mais
            recente na janela de FPS (ver `FrameAggregator`).
        window_ms: janela (ms) do 1% low e de retenção por `pid`
            (padrão 10000).
        fps_window_ms: janela (ms) do FPS corrente (padrão 1000).
        sample_interval_ms: intervalo mínimo (ms) entre amostras
            publicadas (padrão 500).
    """

    def __init__(
        self,
        port: int = DEFAULT_FRAME_UDP_PORT,
        pid: Optional[int] = None,
        window_ms: int = 10_000,
        fps_window_ms: int = 1_000,
        sample_interval_ms: int = 500,
    ) -> None:
        super().__init__()
        if (
            isinstance(sample_interval_ms, bool)
            or not isinstance(sample_interval_ms, (int, float))
            or sample_interval_ms < 0
        ):
            raise ValueError("sample_interval_ms must be a non-negative number")
        # FrameAggregator valida window_ms/fps_window_ms/pid (task 5.1/5.2).
        self.aggregator = FrameAggregator(
            window_ms=window_ms, fps_window_ms=fps_window_ms, pid=pid
        )
        self.port = DEFAULT_FRAME_UDP_PORT if port is None else int(port)
        self.pid = pid
        self.window_ms = window_ms
        self.fps_window_ms = fps_window_ms
        self.sample_interval_ms = sample_interval_ms

        self.sock: Optional[socket.socket] = None
        self._last_sample_at: Optional[float] = None

    def open(self) -> None:
        if self.sock is not None:
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(("127.0.0.1", self.port))
        except OSError:
            logger.error(
                "Could not bind to frame UDP port %d", self.port, exc_info=True
            )
            try:
                sock.close()
            except OSError:
                pass
            self.sock = None
            return
        self.sock = sock
        logger.info("Frame UDP listener bound to UDP port %d", self.port)

    def close(self) -> None:
        sock, self.sock = self.sock, None
        if sock is None:
            return
        try:
            sock.close()
        except OSError:
            pass

    def receive_telemetry(self) -> Optional[FrameTelemetry]:
        sock = self.sock
        if sock is None:
            return None
        try:
            ready, _, _ = select.select([sock], [], [], RECEIVE_TIMEOUT_S)
        except (OSError, ValueError):
            # Socket fechado concorrentemente por close(): encerra silenciosamente.
            return None
        if not ready:
            return None

        # Drenagem: consome todos os datagramas já disponíveis sem bloquear
        # (select de timeout zero entre recepções, D8).
        received_valid = False
        while True:
            try:
                data, _addr = sock.recvfrom(_BUFFER_SIZE)
            except (BlockingIOError, OSError):
                break
            if data:
                parsed = parse_datagram(data)
                if parsed is not None:
                    received_valid = True
                    self.aggregator.add_datagram(parsed)
            try:
                ready, _, _ = select.select([sock], [], [], 0)
            except (OSError, ValueError):
                break
            if not ready:
                break

        if not received_valid:
            return None

        now = time.monotonic()
        if (
            self._last_sample_at is not None
            and (now - self._last_sample_at) * 1000 < self.sample_interval_ms
        ):
            return None
        sample = self.aggregator.sample()
        if sample is None:
            return None
        self._last_sample_at = now
        return sample
