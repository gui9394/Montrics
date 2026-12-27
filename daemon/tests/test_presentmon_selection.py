"""Origem do FPS no Windows: o processo em foco ou o de mais quadros."""

from montrics_daemon.frame_bridge.selection import SourceSelector
from montrics_daemon.hardware_monitor.frame.udp_frames import FrameAggregator

SECOND = 1_000_000_000


class Focus:
    def __init__(self, window=None):
        self.window = window

    def __call__(self):
        return self.window


def play(selector, rates, *, start=0.0, seconds=2.0):
    """Intercala os presents de cada ``pid: (executável, fps)``; devolve os pids emitidos no último segundo."""
    events = []
    for pid, (name, fps) in rates.items():
        for index in range(int(seconds * fps)):
            events.append((int((start + index / fps) * SECOND) + pid, pid, name))
    emitted = []
    for t_ns, pid, name in sorted(events):
        if selector.accept(pid, name, t_ns) and t_ns >= (start + seconds - 1.0) * SECOND:
            emitted.append(pid)
    return set(emitted)


def test_focused_game_wins_over_a_faster_process():
    selector = SourceSelector(Focus((1, "game.exe")))
    assert play(selector, {1: ("game.exe", 60), 2: ("other.exe", 144)}) == {1}


def test_desktop_in_focus_picks_the_highest_fps():
    selector = SourceSelector(Focus((900, "explorer.exe")))
    assert play(selector, {1: ("slow.exe", 30), 2: ("fast.exe", 120)}) == {2}


def test_idle_focused_app_does_not_hide_the_game():
    selector = SourceSelector(Focus((1, "notepad.exe")))
    assert play(selector, {1: ("notepad.exe", 2), 2: ("game.exe", 120)}) == {2}


def test_focused_window_whose_child_process_draws():
    selector = SourceSelector(Focus((10, "chrome.exe")))
    assert play(selector, {11: ("chrome.exe", 60), 2: ("game.exe", 144)}) == {11}


def test_source_follows_the_focus():
    focus = Focus((1, "a.exe"))
    selector = SourceSelector(focus)
    rates = {1: ("a.exe", 60), 2: ("b.exe", 90)}
    assert play(selector, rates) == {1}
    focus.window = (2, "b.exe")
    assert play(selector, rates, start=2.0) == {2}


def test_similar_rates_without_focus_do_not_flap():
    selector = SourceSelector(Focus(None))
    play(selector, {1: ("a.exe", 60), 2: ("b.exe", 58)})
    first = selector.source
    assert play(selector, {1: ("a.exe", 60), 2: ("b.exe", 63)}, start=2.0) == {first}


def test_returning_to_a_source_does_not_create_a_slow_frame():
    """O ``seq`` salta na volta, e o agregador não mede a pausa como frametime."""
    aggregator = FrameAggregator()
    for seq in (1, 2, 3):
        aggregator.add(1, seq, seq * 16_000_000)
    assert aggregator.add(1, 9, 144_000_000) is None
    assert aggregator.add(1, 10, 160_000_000) == 16.0


def test_status_names_the_focus_the_source_and_the_others():
    selector = SourceSelector(Focus((1, "game.exe")))
    play(selector, {1: ("game.exe", 60), 2: ("other.exe", 144)})
    status = selector.status()
    assert status.startswith("foco=game.exe | origem=game.exe pid=1 ")
    assert "(em foco)" in status
    assert "outros: other.exe " in status
