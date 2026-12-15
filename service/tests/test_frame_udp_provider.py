import json
import logging
import os
import socket
import sys
import time

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from hardware_monitor.frame.frame_udp import FrameUdpProvider

MS = 1_000_000
STEP_NS = 16_666_667  # ~16,67 ms -> 60 fps
T0 = 1_000_000_000  # 1000 s em ns
PID = 1234


def free_port() -> int:
    """Porta efêmera de loopback livre para o provedor vincular."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]
    finally:
        sock.close()


@pytest.fixture
def sender():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        yield sock
    finally:
        sock.close()


@pytest.fixture
def open_provider():
    providers = []

    def _open(**kwargs):
        kwargs.setdefault("port", free_port())
        provider = FrameUdpProvider(**kwargs)
        provider.open()
        assert provider.sock is not None
        providers.append(provider)
        return provider

    yield _open
    for provider in providers:
        provider.close()


def send_frame(sock, port, pid, seq, t_ns):
    payload = json.dumps({"pid": pid, "seq": seq, "t_ns": t_ns}).encode()
    sock.sendto(payload, ("127.0.0.1", port))


def send_frames(sock, port, count, *, pid=PID, seq=1, t_ns=T0, step_ns=STEP_NS):
    """Envia `count` quadros consecutivos; devolve o próximo (seq, t_ns)."""
    for offset in range(count):
        send_frame(sock, port, pid, seq + offset, t_ns + offset * step_ns)
    return seq + count, t_ns + count * step_ns


# --- recepção ------------------------------------------------------------


def test_receives_stream_and_publishes_sample(open_provider, sender):
    provider = open_provider()
    send_frames(sender, provider.port, 61)

    sample = provider.receive_telemetry()

    assert sample is not None
    assert sample.fps_out == 60
    assert sample.fps_app == 60
    assert sample.ft_out == 16.67
    assert sample.ft_app == 16.67
    assert sample.fps_app_min == 0  # N=60 < 100: sem 1% low (D6)
    assert sample.fg_active is False


def test_invalid_datagrams_ignored_between_valid(open_provider, sender):
    provider = open_provider()
    seq, t_ns = send_frames(sender, provider.port, 2)

    sender.sendto(b"not json", ("127.0.0.1", provider.port))
    old_payload = {
        "fps_app": 60,
        "fps_app_min": 59,
        "ft_app": 16.67,
        "fps_out": 60,
        "fps_out_min": 59,
        "ft_out": 16.67,
        "fg_active": False,
    }
    sender.sendto(json.dumps(old_payload).encode(), ("127.0.0.1", provider.port))
    sender.sendto(b'{"pid":1234,"seq":99}', ("127.0.0.1", provider.port))

    send_frames(sender, provider.port, 9, seq=seq, t_ns=t_ns)

    sample = provider.receive_telemetry()
    assert sample is not None
    assert sample.fps_out == 60
    assert sample.ft_out == 16.67


# --- drain -----------------------------------------------------------------


def test_drain_consumes_all_queued_datagrams_in_one_read(open_provider, sender):
    provider = open_provider()
    send_frames(sender, provider.port, 10)

    sample = provider.receive_telemetry()

    assert sample is not None
    # Os 10 datagramas foram consumidos nesta única leitura (9 amostras).
    assert len(provider.aggregator.samples(PID)) == 9
    # Nada restou no socket: a leitura seguinte expira sem amostra.
    assert provider.receive_telemetry() is None


# --- cadência --------------------------------------------------------------


def test_cadence_publishes_at_most_one_sample_per_interval(open_provider, sender):
    provider = open_provider(sample_interval_ms=400)
    seq, t_ns = send_frames(sender, provider.port, 10)

    assert provider.receive_telemetry() is not None

    seq, t_ns = send_frames(sender, provider.port, 10, seq=seq, t_ns=t_ns)
    # Dentro do intervalo de 400 ms: drena/alimenta, mas não publica.
    assert provider.receive_telemetry() is None

    time.sleep(0.45)
    send_frames(sender, provider.port, 10, seq=seq, t_ns=t_ns)
    sample = provider.receive_telemetry()
    assert sample is not None
    assert sample.ft_out == 16.67


# --- timeout / bind / close --------------------------------------------------


def test_socket_timeout_returns_none_after_limited_wait(open_provider):
    provider = open_provider()

    start = time.monotonic()
    assert provider.receive_telemetry() is None
    elapsed = time.monotonic() - start

    # Espera do primeiro datagrama limitada a ~0,5 s (D8), sem laço ocupado.
    assert 0.4 <= elapsed < 2.0


def test_bind_failure_logs_error_and_continues_without_socket(caplog):
    holder = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    holder.bind(("127.0.0.1", 0))
    port = holder.getsockname()[1]
    provider = FrameUdpProvider(port=port)
    try:
        with caplog.at_level(
            logging.ERROR, logger="hardware_monitor.frame.frame_udp"
        ):
            provider.open()

        assert provider.sock is None
        errors = [r for r in caplog.records if r.levelno == logging.ERROR]
        assert errors and any(str(port) in r.getMessage() for r in errors)
        assert provider.receive_telemetry() is None
    finally:
        provider.close()
        holder.close()


def test_close_releases_socket_and_is_idempotent(open_provider):
    provider = open_provider()
    port = provider.port

    provider.close()
    assert provider.sock is None
    provider.close()  # segundo close é no-op

    start = time.monotonic()
    assert provider.receive_telemetry() is None
    assert time.monotonic() - start < 0.4  # sem socket, não espera 0,5 s

    # A porta foi liberada: um novo provedor vincula nela.
    successor = FrameUdpProvider(port=port)
    try:
        successor.open()
        assert successor.sock is not None
    finally:
        successor.close()


def test_defaults_without_reading_layer_env(monkeypatch):
    monkeypatch.setenv("MONTRICS_LAYER_PORT", "9999")
    monkeypatch.setenv("MONTRICS_CAPTURE_PORT", "9998")

    provider = FrameUdpProvider()

    assert provider.port == 9881
    assert provider.pid is None
    assert provider.window_ms == 10_000
    assert provider.fps_window_ms == 1_000
    assert provider.sample_interval_ms == 500
    assert provider.sock is None
