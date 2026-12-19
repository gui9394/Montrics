import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from montrics_daemon.hardware_monitor.frame.udp_frames import FrameAggregator, parse_datagram

MS = 1_000_000
T0 = 1_000_000_000  # 1000 s em ns


def frame(pid=1234, seq=1, t_ns=T0):
    return (pid, seq, t_ns)


def feed_seq(agg, pid, seqs, *, start_t_ns=T0, step_ms=20):
    """Alimenta seqs consecutivos espaçados de step_ms a partir de start."""
    results = []
    for i, seq in enumerate(seqs):
        results.append(agg.add(pid, seq, start_t_ns + i * step_ms * MS))
    return results


# --- parse_datagram ---------------------------------------------------

def test_parse_valid_canonical_datagram():
    assert parse_datagram(b'{"pid":1234,"seq":42,"t_ns":123456789}') == (1234, 42, 123456789)


def test_parse_valid_with_whitespace_and_zero_values():
    assert parse_datagram(b'  {"pid": 0, "seq": 0, "t_ns": 0}\n') == (0, 0, 0)


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"   ",
        b"not json",
        b'{"pid":1,"seq":2,"t_ns":3',  # JSON truncado
        b'{"pid":1,"seq":2,"t_ns":3} garbage',
        b'{"pid":1,"seq":2,"t_ns":3}\n{"pid":1,"seq":3,"t_ns":4}',  # duas linhas
        b"[1,2,3]",
        b"42",
        b'{"pid":1,"seq":2}',  # chave ausente
        b'{"pid":1,"seq":2,"t_ns":3,"extra":4}',  # chave extra
        b'{"pid":1,"seq":2,"t_ns":3,"pid":9}',  # chave duplicada
        b'{"pid":1.0,"seq":2,"t_ns":3}',  # float, mesmo integral
        b'{"pid":1,"seq":2,"t_ns":3.5}',
        b'{"pid":"1","seq":2,"t_ns":3}',
        b'{"pid":true,"seq":2,"t_ns":3}',  # bool não é int
        b'{"pid":1,"seq":2,"t_ns":null}',
        b'{"pid":-1,"seq":2,"t_ns":3}',
        b'{"pid":1,"seq":-2,"t_ns":3}',
        b'{"pid":1,"seq":2,"t_ns":-3}',
        b"\xff\xfe",  # utf-8 inválido
    ],
)
def test_parse_rejects_invalid_datagrams(raw):
    assert parse_datagram(raw) is None


def test_parse_rejects_canonical_seven_key_payload():
    raw = (
        b'{"fps_app":60,"fps_app_min":50,"ft_app":16.67,'
        b'"fps_out":60,"fps_out_min":50,"ft_out":16.67,"fg_active":false}'
    )
    assert parse_datagram(raw) is None


def test_parse_rejects_non_bytes_input():
    assert parse_datagram('{"pid":1,"seq":2,"t_ns":3}') is None
    assert parse_datagram(None) is None


# --- FrameAggregator: linha de base e aceitação de deltas --------------

def test_first_frame_sets_baseline_without_sample():
    agg = FrameAggregator()
    assert agg.add(*frame(seq=7)) is None
    state = agg.get_state(1234)
    assert state is not None
    assert state.last_seq == 7
    assert state.last_t_ns == T0
    assert agg.samples(1234) == ()


def test_continuous_stream_generates_sample_per_frame():
    agg = FrameAggregator()
    results = feed_seq(agg, 1234, [1, 2, 3, 4], step_ms=20)
    assert results[0] is None
    assert results[1:] == pytest.approx([20.0, 20.0, 20.0])
    assert agg.samples(1234) == (
        (T0 + 20 * MS, 20.0),
        (T0 + 40 * MS, 20.0),
        (T0 + 60 * MS, 20.0),
    )


def test_seq_skip_discards_delta_and_rebases_on_current_frame():
    agg = FrameAggregator()
    assert agg.add(1, 10, T0) is None
    assert agg.add(1, 11, T0 + 20 * MS) == pytest.approx(20.0)
    # seq 12 perdido: sem amostra para o 13, que vira a nova linha de base.
    assert agg.add(1, 13, T0 + 60 * MS) is None
    # O próximo delta é medido a partir do 13, não do 11.
    assert agg.add(1, 14, T0 + 80 * MS) == pytest.approx(20.0)
    assert [ft for _, ft in agg.samples(1)] == pytest.approx([20.0, 20.0])


def test_gap_over_250ms_discards_delta_but_keeps_prior_samples():
    agg = FrameAggregator()
    feed_seq(agg, 1, [1, 2, 3], step_ms=20)  # amostras em +20 e +40 ms
    # 400 ms de ociosidade: delta descartado, amostras anteriores preservadas.
    assert agg.add(1, 4, T0 + 440 * MS) is None
    assert agg.add(1, 5, T0 + 460 * MS) == pytest.approx(20.0)
    assert [t for t, _ in agg.samples(1)] == [T0 + 20 * MS, T0 + 40 * MS, T0 + 460 * MS]


def test_delta_exactly_250ms_accepted_and_just_above_rejected():
    agg = FrameAggregator()
    agg.add(1, 1, T0)
    assert agg.add(1, 2, T0 + 250 * MS) == pytest.approx(250.0)
    assert agg.add(1, 3, T0 + 500 * MS + 1) is None


def test_low_rate_200ms_deltas_are_accepted():
    agg = FrameAggregator()
    results = feed_seq(agg, 1, [1, 2, 3, 4], step_ms=200)
    assert results[1:] == pytest.approx([200.0, 200.0, 200.0])


def test_zero_and_negative_delta_ignored_preserving_baseline():
    agg = FrameAggregator()
    agg.add(1, 1, T0)
    assert agg.add(1, 2, T0) is None  # delta zero
    assert agg.add(1, 2, T0 - 5 * MS) is None  # t_ns anterior: fora de ordem
    state = agg.get_state(1)
    assert (state.last_seq, state.last_t_ns) == (1, T0)
    # A linha de base original segue valendo para o próximo quadro válido.
    assert agg.add(1, 2, T0 + 20 * MS) == pytest.approx(20.0)


def test_duplicate_and_out_of_order_frames_ignored():
    agg = FrameAggregator()
    feed_seq(agg, 1, [1, 2], step_ms=20)
    assert agg.add(1, 2, T0 + 20 * MS) is None  # duplicado exato
    assert agg.add(1, 2, T0 + 40 * MS) is None  # seq repetido, t_ns novo
    assert agg.add(1, 1, T0 + 60 * MS) is None  # fora de ordem
    state = agg.get_state(1)
    assert (state.last_seq, state.last_t_ns) == (2, T0 + 20 * MS)
    assert agg.add(1, 3, T0 + 40 * MS) == pytest.approx(20.0)


# --- Janela, expiração e múltiplos pid --------------------------------

def test_samples_trimmed_to_window():
    agg = FrameAggregator(window_ms=100)
    feed_seq(agg, 1, [1, 2, 3, 4, 5, 6, 7], step_ms=20)
    # Janela [T0+20ms, T0+120ms]: a amostra de +20ms é a fronteira inclusiva.
    assert [t for t, _ in agg.samples(1)] == [T0 + i * 20 * MS for i in range(1, 7)]


def test_prune_discards_inactive_pid_state():
    agg = FrameAggregator(window_ms=1000)
    agg.add(1, 1, T0)
    agg.add(1, 2, T0 + 20 * MS)
    agg.add(2, 1, T0 + 1000 * MS)  # exatamente window_ms: pid 1 fica
    assert 1 in agg
    agg.add(2, 2, T0 + 1021 * MS)  # pid 1 inativo há mais de window_ms
    assert 1 not in agg
    assert agg.get_state(1) is None
    assert 2 in agg


def test_prune_with_explicit_now():
    agg = FrameAggregator(window_ms=1000)
    agg.add(1, 1, T0)
    agg.prune(T0 + 1001 * MS)
    assert len(agg) == 0


def test_multi_pid_states_are_independent():
    agg = FrameAggregator()
    assert agg.add(111, 1, T0) is None
    assert agg.add(222, 1, T0) is None
    assert agg.add(111, 2, T0 + 20 * MS) == pytest.approx(20.0)
    assert agg.add(222, 2, T0 + 50 * MS) == pytest.approx(50.0)
    # Perda de seq num pid não afeta o outro.
    assert agg.add(111, 4, T0 + 60 * MS) is None
    assert agg.add(222, 3, T0 + 100 * MS) == pytest.approx(50.0)
    assert [ft for _, ft in agg.samples(111)] == pytest.approx([20.0])
    assert [ft for _, ft in agg.samples(222)] == pytest.approx([50.0, 50.0])
    assert set(agg.pids()) == {111, 222}


def test_fixed_pid_ignores_other_processes():
    agg = FrameAggregator(pid=1234)
    assert agg.add(9999, 1, T0) is None
    assert 9999 not in agg
    assert agg.add(1234, 1, T0) is None
    assert agg.add(1234, 2, T0 + 20 * MS) == pytest.approx(20.0)


def test_feed_parses_and_ignores_invalid_datagrams():
    agg = FrameAggregator()
    assert agg.feed(b'{"pid":5,"seq":1,"t_ns":1000000000}') is None
    assert agg.feed(b'{"fps_out":60}') is None
    assert agg.feed(b'garbage') is None
    assert agg.feed(b'{"pid":5,"seq":2,"t_ns":1020000000}') == pytest.approx(20.0)


def test_add_datagram_accepts_parsed_tuple():
    agg = FrameAggregator()
    assert agg.add_datagram(frame(9, 1, T0)) is None
    assert agg.add_datagram(frame(9, 2, T0 + 16 * MS)) == pytest.approx(16.0)


@pytest.mark.parametrize("kwargs", [{"window_ms": 0}, {"window_ms": -1}, {"fps_window_ms": 0}])
def test_invalid_window_rejected(kwargs):
    with pytest.raises(ValueError):
        FrameAggregator(**kwargs)
