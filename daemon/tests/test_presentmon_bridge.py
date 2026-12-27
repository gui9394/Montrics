"""Ponte PresentMon → datagrama UDP ``{pid, seq, t_ns}``. Não altera o FrameUdpProvider."""

import io

from montrics_daemon.frame_bridge.presentmon import (
    PresentMonBridge,
    format_datagram,
    iter_presentmon_lines,
    presentmon_command,
)


def test_v1_csv_skips_desktop_and_dropped_frames():
    csv = "\n".join(
        [
            "Application,ProcessID,Dropped,TimeInSeconds",
            "dwm.exe,100,0,1.000",
            "game.exe,200,0,1.000",
            "game.exe,200,1,1.016",
            "game.exe,200,0,1.032",
        ]
    )
    bridge = PresentMonBridge()
    frames = [bridge.feed_line(line) for line in csv.splitlines()]
    frames = [frame for frame in frames if frame is not None]

    assert frames == [
        {"pid": 200, "seq": 1, "t_ns": 1_000_000_000},
        {"pid": 200, "seq": 2, "t_ns": 1_032_000_000},
    ]
    assert format_datagram(frames[0]) == b'{"pid":200,"seq":1,"t_ns":1000000000}'


def test_v2_csv_uses_qpc_and_skips_frames_that_were_not_displayed():
    csv = "\n".join(
        [
            "Application,ProcessID,CPUStartQPC,DisplayedTime",
            "dwm.exe,4,1000,16.6",
            "game.exe,9,2000,NA",
            "game.exe,9,3000,16.6",
            "other.exe,8,3200,16.6",
            "game.exe,9,2500,16.6",
            "game.exe,9,4500,16.7",
        ]
    )
    bridge = PresentMonBridge(process_name="game.exe", qpc_frequency=1000)
    frames = [bridge.feed_line(line) for line in csv.splitlines()]
    frames = [frame for frame in frames if frame is not None]

    assert frames == [
        {"pid": 9, "seq": 1, "t_ns": 3_000_000_000},
        {"pid": 9, "seq": 2, "t_ns": 4_500_000_000},
    ]


def test_presentmon_26_time_in_ms_emits_the_app_and_skips_the_desktop():
    csv = "\n".join(
        [
            "Application,ProcessID,PresentMode,TimeInMs,MsUntilDisplayed",
            "dwm.exe,4,Hardware: Legacy Flip,8.0,6.0",
            "chrome.exe,7,Composed: Flip,16.7,5.6",
            "chrome.exe,7,Composed: Flip,33.4,5.6",
        ]
    )
    bridge = PresentMonBridge()
    frames = [bridge.feed_line(line) for line in csv.splitlines()]
    frames = [frame for frame in frames if frame is not None]

    assert frames == [
        {"pid": 7, "seq": 1, "t_ns": 16_700_000},
        {"pid": 7, "seq": 2, "t_ns": 33_400_000},
    ]


def test_presentmon_command_streams_displayed_frames_to_stdout():
    command = presentmon_command(r"C:\Tools\PresentMon.exe")
    assert command[0].endswith("PresentMon.exe")
    assert "--output_stdout" in command
    assert "--exclude_dropped" in command
    assert "--stop_existing_session" not in command
    assert "--stop_existing_session" in presentmon_command(command[0], stop_existing=True)


def test_utf16_stdout_from_presentmon_still_emits_the_game():
    raw = "\n".join(
        [
            "Application,ProcessID,Dropped,TimeInSeconds",
            "dwm.exe,100,0,1.000",
            "Meu Jogo.exe,7408,0,1.016",
        ]
    ).encode("utf-16")
    bridge = PresentMonBridge()
    frames = [bridge.feed_line(line) for line in iter_presentmon_lines(io.BytesIO(raw))]
    frames = [frame for frame in frames if frame is not None]

    assert frames == [{"pid": 7408, "seq": 1, "t_ns": 1_016_000_000}]


def test_utf16_without_bom_still_emits_the_game():
    raw = "Application,ProcessID,Dropped,TimeInSeconds\ngame.exe,3,0,1.000\n".encode("utf-16-le")
    bridge = PresentMonBridge()
    frames = [bridge.feed_line(line) for line in iter_presentmon_lines(io.BytesIO(raw))]
    frames = [frame for frame in frames if frame is not None]

    assert frames == [{"pid": 3, "seq": 1, "t_ns": 1_000_000_000}]
