"""Desenha no console a tela que o CYD receberia.

Escuta o UDP de quadros e, no Windows, inicia o PresentMon quando o
executável está no PATH, em MONTRICS_PRESENTMON ou em
%LOCALAPPDATA%\\Montrics\\PresentMon\\PresentMon.exe. Não abre a serial.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, is_dataclass
from typing import Any, Callable, Optional

from .config.manager import ConfigManager
from .config.models import DaemonConfig
from .hardware_monitor.base import TelemetryProvider
from .hardware_monitor.cpu.core import build_cpu_provider
from .hardware_monitor.frame.frame_udp import DEFAULT_FRAME_UDP_PORT, FrameUdpProvider
from .hardware_monitor.gpu.factory import build_gpu_provider
from .hardware_monitor.memory.core import build_memory_provider
from .hardware_monitor.network.core import build_network_provider

logger = logging.getLogger("montrics_daemon.preview")

ProviderFactory = Callable[[str, dict[str, Any]], TelemetryProvider]


def build_preview_provider(monitor_id: str, cfg: dict[str, Any]) -> TelemetryProvider:
    """Mesmas fábricas do daemon, inclusive o UDP de quadros."""
    mon_type = cfg.get("type")
    if mon_type == "cpu":
        return build_cpu_provider(socket_id=int(cfg.get("socket_id", 0)), monitor_id=monitor_id)
    if mon_type == "memory":
        return build_memory_provider(monitor_id=monitor_id)
    if mon_type == "gpu":
        return build_gpu_provider(gpu_id=str(cfg.get("gpu_id", "") or ""), monitor_id=monitor_id)
    if mon_type == "network":
        return build_network_provider(interfaces=cfg.get("interfaces") or [], monitor_id=monitor_id)
    if mon_type == "frame_udp":
        port = cfg.get("port", DEFAULT_FRAME_UDP_PORT)
        if type(port) is not int:
            port = DEFAULT_FRAME_UDP_PORT
        return FrameUdpProvider(port=port)
    raise ValueError(f"Unsupported monitor type {mon_type!r} for monitor {monitor_id!r}")


def _contribution(provider: TelemetryProvider, sample: Any) -> tuple[dict[str, Any], bool]:
    if sample is None:
        return provider.schema(), False
    if is_dataclass(sample):
        return asdict(sample), True
    if isinstance(sample, dict):
        return dict(sample), True
    logger.error("Amostra de telemetria ignorada: %s", type(sample).__name__)
    return provider.schema(), False


class PreviewSampler:
    """Mantém os provedores abertos para a segunda leitura ter uso de CPU e vazão de rede."""

    def __init__(
        self,
        config: DaemonConfig,
        provider_factory: ProviderFactory = build_preview_provider,
        stale_s: float = 2.0,
    ):
        self._stale = max(0.0, float(stale_s))
        self._held: dict[str, tuple[dict[str, Any], float]] = {}
        self._open: list[tuple[str, TelemetryProvider]] = []
        self._closed = False
        try:
            for monitor_id, cfg in config.monitors.items():
                provider = provider_factory(monitor_id, cfg)
                provider.open()
                self._open.append((monitor_id, provider))
        except Exception:
            self.close()
            raise

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        for _monitor_id, provider in reversed(self._open):
            try:
                provider.close()
            except Exception:
                logger.debug("Falha ao fechar provedor de prévia", exc_info=True)

    def read(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"type": "data"}
        status: dict[str, bool] = {}
        now = time.monotonic()
        for monitor_id, provider in self._open:
            try:
                sample = provider.read()
            except Exception:
                logger.error("Falha ao ler o monitor '%s' para a prévia", monitor_id, exc_info=True)
                sample = None
            if sample is None:
                held = self._held.get(monitor_id)
                if held is not None and now - held[1] <= self._stale:
                    payload[monitor_id] = dict(held[0])
                    status[monitor_id] = True
                    continue
                contribution, available = provider.schema(), False
            else:
                contribution, available = _contribution(provider, sample)
                if available:
                    self._held[monitor_id] = (dict(contribution), now)
            payload[monitor_id] = contribution
            status[monitor_id] = available
        payload["_status"] = status
        return payload


def sample_payload(
    config: DaemonConfig,
    *,
    pause: float = 0.4,
    provider_factory: ProviderFactory = build_preview_provider,
) -> dict[str, Any]:
    """Uma amostra no formato do pacote serial `data`. A primeira leitura só arma os contadores."""
    sampler = PreviewSampler(config, provider_factory)
    try:
        sampler.read()
        if pause > 0:
            time.sleep(pause)
        return sampler.read()
    finally:
        sampler.close()


def _pause_seconds(config: DaemonConfig) -> float:
    return max(0.4, float(config.hardware.poll_interval) / 1000.0)


def _block(payload: dict[str, Any], monitor_id: str) -> dict[str, Any]:
    block = payload.get(monitor_id)
    return block if isinstance(block, dict) else {}


def _num(block: dict[str, Any], key: str) -> float:
    value = block.get(key, 0)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    return float(value)


def find_presentmon() -> Optional[str]:
    """Executável do PresentMon, ou None."""
    configured = os.environ.get("MONTRICS_PRESENTMON", "").strip()
    if configured and os.path.isfile(configured):
        return configured
    local = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Montrics", "PresentMon", "PresentMon.exe")
    if local and os.path.isfile(local):
        return local
    return shutil.which("PresentMon.exe") or shutil.which("PresentMon")


def frame_udp_port(config: DaemonConfig) -> Optional[int]:
    for cfg in config.monitors.values():
        if cfg.get("type") != "frame_udp":
            continue
        port = cfg.get("port", DEFAULT_FRAME_UDP_PORT)
        if type(port) is not int or not 1 <= port <= 65535:
            return DEFAULT_FRAME_UDP_PORT
        return port
    return None


def uses_presentmon() -> bool:
    """No Linux os quadros vêm da daemon-frame-capture, direto na porta UDP."""
    return os.name == "nt"


def start_frame_bridge(config: DaemonConfig) -> Optional[subprocess.Popen]:
    """Sobe a ponte do PresentMon. Sem o executável, o FPS do console fica 0."""
    if not uses_presentmon():
        return None
    port = frame_udp_port(config)
    executable = find_presentmon()
    if port is None or not executable:
        if port is not None:
            logger.warning("PresentMon não encontrado; FPS permanece 0.")
        return None
    try:
        return subprocess.Popen(
            [
                sys.executable,
                "-m",
                "montrics_daemon.frame_bridge",
                "--presentmon",
                executable,
                "--port",
                str(port),
            ]
        )
    except OSError:
        logger.error("Não foi possível iniciar a ponte de FPS", exc_info=True)
        return None


def stop_frame_bridge(process: Optional[subprocess.Popen]) -> None:
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()


def format_console(payload: dict[str, Any], *, fps_note: str = "") -> str:
    """Texto do display: os mesmos blocos do layout 320x240, com o nome que a máquina informou."""
    cpu = _block(payload, "cpu")
    ram = _block(payload, "ram")
    gpu = _block(payload, "gpu")
    frame = _block(payload, "frame")
    cpu_name = str(cpu.get("name") or "").strip() or "—"
    gpu_name = str(gpu.get("name") or "").strip() or "—"
    vram_gb = (_num(gpu, "vram_use") + _num(gpu, "vram_shared")) / 1024.0
    lines = [
        "Montrics",
        "",
        f"CPU  {cpu_name}",
        f"  {int(_num(cpu, 'use')):>3} %     {int(_num(cpu, 'temp')):>3} °C",
        f"  {int(_num(cpu, 'clock')):>4} MHz   {_num(ram, 'use') / 1024.0:>4.1f} GB",
        "",
        f"GPU  {gpu_name}",
        f"  {int(_num(gpu, 'use')):>3} %     {int(_num(gpu, 'temp')):>3} °C",
        f"  {int(_num(gpu, 'clock')):>4} MHz   {vram_gb:>4.1f} GB",
        "",
        "Framerate",
        f"  {int(_num(frame, 'fps_out')):>3} FPS   {int(_num(frame, 'fps_out_min')):>3} min",
    ]
    if fps_note:
        lines.append(f"  {fps_note}")
    return "\n".join(lines) + "\n"


def _write_console(payload: dict[str, Any], *, fps_note: str = "") -> None:
    sys.stdout.write("\033[H\033[J" + format_console(payload, fps_note=fps_note))
    sys.stdout.flush()


def presentmon_log_path() -> str:
    return os.path.join(tempfile.gettempdir(), "montrics-presentmon.log")


def _read_presentmon_log() -> str:
    """O PresentMon grava o log em UTF-16. Um decode UTF-8 esconde o 'access denied'."""
    try:
        with open(presentmon_log_path(), "rb") as handle:
            raw = handle.read(8192)
    except OSError:
        return ""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    if b"\x00" in raw[:200]:
        return raw.decode("utf-16-le", errors="replace")
    return raw.decode("utf-8", errors="replace")


def _presentmon_denied() -> bool:
    """True quando o Windows recusou a sessão de rastreio do PresentMon."""
    text = _read_presentmon_log().lower()
    return "access denied" in text or "acesso negado" in text


def _presentmon_capturing() -> bool:
    """True quando um PresentMon elevado ainda está medindo, fora deste processo."""
    if os.name != "nt":
        return False
    try:
        completed = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq PresentMon.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return "presentmon.exe" in (completed.stdout or "").lower()


def _fps_note(process: Optional[subprocess.Popen]) -> str:
    if not uses_presentmon():
        return ""
    if process is None:
        return "PresentMon ausente"
    if process.poll() is None:
        return ""
    if _presentmon_capturing():
        return ""
    if _presentmon_denied():
        return "PresentMon precisa de administrador"
    return "PresentMon encerrou"


def run_console(config: DaemonConfig, *, once: bool, pause: float) -> int:
    sampler = PreviewSampler(config, stale_s=float(config.hardware.stale_timeout) / 1000.0)
    bridge = start_frame_bridge(config)
    interval = max(0.2, float(config.device.poll_interval) / 1000.0)
    try:
        sampler.read()
        if pause > 0:
            time.sleep(pause)
        _write_console(sampler.read(), fps_note=_fps_note(bridge))
        if once:
            return 0
        while True:
            time.sleep(interval)
            _write_console(sampler.read(), fps_note=_fps_note(bridge))
    except KeyboardInterrupt:
        return 0
    finally:
        stop_frame_bridge(bridge)
        sampler.close()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mostra no console a tela que o display externo receberia.",
    )
    parser.add_argument("--once", action="store_true", help="Escreve uma amostra e termina.")
    args = parser.parse_args(argv)
    config = ConfigManager().load()
    return run_console(config, once=args.once, pause=_pause_seconds(config))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    raise SystemExit(main())
