import importlib.util
from pathlib import Path

_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "preview_layout.py"
_SPEC = importlib.util.spec_from_file_location("preview_layout", _SCRIPT_PATH)
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)


def test_preview_evaluate_two_key_addition_and_scaling():
    data = {"vram_use": 4096, "vram_shared": 1024, "cpu_clock": 4250}
    assert _MOD.evaluate_value_expr("vram_use + vram_shared", data) == 5120.0
    assert _MOD.evaluate_value_expr("(vram_use + vram_shared) / 1024", data) == 5.0
    assert _MOD.evaluate_value_expr("cpu_clock / 1000", data) == 4.25
    assert _MOD.evaluate_value_expr("(vram_use - vram_shared) / 1024", data) == 3.0


def test_preview_evaluate_nested_dot_paths_and_conditions():
    data = {
        "cpu": {"clock": 4250, "temp": 72},
        "gpu0": {"vram_use": 4096, "vram_shared": 1024},
        "frame": {"fg_active": True},
        "net": {"down": 5120},
    }
    assert _MOD.evaluate_value_expr("cpu.clock / 1000", data) == 4.25
    assert _MOD.evaluate_value_expr("gpu0.vram_use + gpu0.vram_shared", data) == 5120.0
    assert _MOD.evaluate_value_expr("(gpu0.vram_use + gpu0.vram_shared) / 1024", data) == 5.0
    assert _MOD.evaluate_value_expr("net.down * 0.008192", data) == 5120 * 0.008192
    assert _MOD.evaluate_condition("frame.fg_active", data) is True
    assert _MOD.evaluate_condition("!frame.fg_active", data) is False
    assert _MOD.evaluate_condition("cpu.temp >= 70", data) is True
    assert _MOD.evaluate_condition("cpu.temp < 70", data) is False
