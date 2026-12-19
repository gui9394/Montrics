import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from montrics_daemon.hardware_monitor.frame.core import FrameTelemetry
from montrics_daemon.hardware_monitor.frame.udp_frames import FrameAggregator, one_percent_low_fps

MS = 1_000_000
T0 = 1_000_000_000  # 1000 s em ns


def feed_frametimes(agg, pid, frametimes_ms, *, start_t_ns=T0, start_seq=1):
    """Alimenta a linha de base + um quadro por frametime (em ms)."""
    agg.add(pid, start_seq, start_t_ns)
    t_ns = start_t_ns
    for i, ft_ms in enumerate(frametimes_ms, start=1):
        t_ns += int(round(ft_ms * MS))
        agg.add(pid, start_seq + i, t_ns)
    return t_ns


def feed_constant(agg, pid, count, step_ms, *, start_t_ns=T0):
    return feed_frametimes(agg, pid, [step_ms] * count, start_t_ns=start_t_ns)


# --- 1% low: fórmula do MangoHud stable --------------------------------


def test_one_percent_low_empty_window_is_zero():
    assert one_percent_low_fps([]) == 0


@pytest.mark.parametrize("n", [1, 40, 99])
def test_one_percent_low_below_100_samples_is_zero(n):
    assert one_percent_low_fps([10.0] * n) == 0


def test_one_percent_low_n100_uses_largest_frametime():
    # idx = floor(0.01 * 100) - 1 = 0 -> maior frametime.
    assert one_percent_low_fps([10.0] * 99 + [20.0]) == 50


def test_one_percent_low_n1000_uses_index_9():
    frametimes = [5.0] * 1000
    frametimes[0:9] = [50.0, 49.0, 48.0, 47.0, 46.0, 45.0, 44.0, 43.0, 42.0]
    frametimes[9] = 40.0  # 10º maior: sorted[9]
    assert one_percent_low_fps(frametimes) == int(1000 / 40.0)


def test_sample_n1000_fps_out_min_uses_index_9():
    agg = FrameAggregator()
    frametimes = [5.0] * 1000
    frametimes[0:9] = [50.0, 49.0, 48.0, 47.0, 46.0, 45.0, 44.0, 43.0, 42.0]
    frametimes[9] = 40.0
    feed_frametimes(agg, 1234, frametimes)

    telemetry = agg.sample()

    assert telemetry is not None
    assert telemetry.fps_out_min == 25  # int(1000 / sorted[9]) = int(1000 / 40)
    assert telemetry.fps_app_min == 25


def test_sample_below_100_samples_fps_out_min_zero_without_sentinel():
    agg = FrameAggregator()
    feed_constant(agg, 1234, 99, 10)

    telemetry = agg.sample()

    assert telemetry is not None
    assert telemetry.fps_out_min == 0
    assert telemetry.fps_app_min == 0
    assert telemetry.fps_out == 100


# --- FPS corrente e frametime em 1 s ------------------------------------


def test_stable_stream_fps_and_frametime():
    agg = FrameAggregator()
    feed_constant(agg, 1234, 60, 16.67)

    telemetry = agg.sample()

    assert telemetry == FrameTelemetry(
        fps_app=60,
        fps_app_min=0,  # N=60 < 100 na janela de 10 s
        ft_app=16.67,
        fps_out=60,
        fps_out_min=0,
        ft_out=16.67,
        fg_active=False,
    )


def test_partial_fps_window_reflects_measured_rate():
    # Só 500 ms de amostras numa janela de 1 s: FPS é a taxa medida
    # (100), não a contagem por segundo cheio (50).
    agg = FrameAggregator()
    feed_constant(agg, 1234, 50, 10)

    telemetry = agg.sample()

    assert telemetry.fps_out == 100
    assert telemetry.ft_out == 10.0


def test_ft_out_rounded_to_two_decimals():
    agg = FrameAggregator()
    agg.add(1234, 1, T0)
    agg.add(1234, 2, T0 + 16_666_000)  # 16,666 ms -> 16,67

    telemetry = agg.sample()

    assert telemetry.ft_out == 16.67
    assert telemetry.ft_app == 16.67
    assert telemetry.fg_active is False


def test_gap_inside_window_preserves_prior_samples():
    agg = FrameAggregator()
    end_t_ns = feed_constant(agg, 1234, 100, 10)  # 100 amostras em 1 s
    # Gap de 400 ms: delta descartado, amostras anteriores preservadas.
    agg.add(1234, 102, end_t_ns + 400 * MS)
    agg.add(1234, 103, end_t_ns + 410 * MS)

    telemetry = agg.sample()

    assert telemetry is not None
    # Janela de 10 s mantém as 101 amostras (sem o gap, N=1 daria 0).
    assert telemetry.fps_out_min == 100
    assert telemetry.ft_out == 10.0


def test_sample_none_when_no_frames():
    assert FrameAggregator().sample() is None
    assert FrameAggregator().selected_pid() is None


def test_sample_none_when_fps_window_has_no_samples():
    agg = FrameAggregator()
    end_t_ns = feed_constant(agg, 1234, 3, 20)
    # Quadro 1,5 s depois reinicia a linha de base sem amostra; as
    # amostras antigas saem da janela de 1 s ancorada no novo quadro.
    agg.add(1234, 5, end_t_ns + 1500 * MS)

    assert agg.sample() is None
    # ...mas continuam retidas na janela de window_ms.
    assert len(agg.samples(1234)) == 3


# --- Seleção de origem ----------------------------------------------------


def test_two_pids_without_filter_selects_most_recent():
    agg = FrameAggregator()
    feed_constant(agg, 111, 3, 20)  # último t_ns = T0 + 60 ms, 50 fps
    feed_constant(agg, 222, 2, 10, start_t_ns=T0 + 100 * MS)  # 100 fps, mais recente

    assert agg.selected_pid() == 222
    telemetry = agg.sample()
    assert telemetry.fps_out == 100
    assert telemetry.ft_out == 10.0


def test_fixed_pid_selects_only_configured_process():
    agg = FrameAggregator(pid=1234)
    feed_constant(agg, 5678, 2, 10)  # ignorado: outro pid
    feed_constant(agg, 1234, 2, 20)  # 50 fps

    assert agg.selected_pid() == 1234
    telemetry = agg.sample()
    assert telemetry.fps_out == 50
    assert telemetry.ft_out == 20.0


def test_fixed_pid_absent_publishes_nothing():
    agg = FrameAggregator(pid=1234)
    feed_constant(agg, 5678, 5, 10)

    assert agg.selected_pid() is None
    assert agg.sample() is None


def test_stale_pid_outside_fps_window_is_not_selected():
    agg = FrameAggregator()
    feed_constant(agg, 111, 2, 20)  # último t_ns = T0 + 40 ms
    # 222 emite 5 s depois: 111 está fora da janela de FPS (1 s) do
    # stream mais recente, logo não é candidato à seleção.
    feed_constant(agg, 222, 2, 20, start_t_ns=T0 + 5000 * MS)

    assert agg.selected_pid() == 222
    telemetry = agg.sample()
    assert telemetry.fps_out == 50
    assert telemetry.ft_out == 20.0


def test_pid_state_expires_after_window_ms():
    agg = FrameAggregator(window_ms=1000)
    feed_constant(agg, 111, 2, 20)
    # Novo stream 5 s depois (mesma base monotônica) apara/expira 111.
    feed_constant(agg, 222, 2, 20, start_t_ns=T0 + 5000 * MS)

    assert 111 not in agg
    assert agg.selected_pid() == 222
