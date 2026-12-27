"""Traduz o CSV do PresentMon para o datagrama ``{"pid","seq","t_ns"}``.

O daemon já agrega FPS. Este módulo não importa ``frame_udp``.
No Windows o PresentMon escreve o CSV em UTF-16 com BOM.
"""

import csv
import io
from typing import BinaryIO, Iterator

_DESKTOP = frozenset(
    {
        "dwm.exe",
        "csrss.exe",
        "explorer.exe",
        "shellexperiencehost.exe",
        "searchhost.exe",
        "startmenuexperiencehost.exe",
        "textinputhost.exe",
        "applicationframehost.exe",
        "systemsettings.exe",
        "sihost.exe",
        "ctfmon.exe",
        "runtimebroker.exe",
        "taskhostw.exe",
        "conhost.exe",
        "dllhost.exe",
        "fontdrvhost.exe",
        "lockapp.exe",
        "widgetservice.exe",
        "widgets.exe",
    }
)


def _executable(application: str) -> str:
    return application.strip().replace("/", "\\").rsplit("\\", 1)[-1].lower()


def presentmon_command(executable: str, *, stop_existing: bool = False) -> list[str]:
    """PresentMon 2.x: CSV dos quadros exibidos na stdout.

    ``stop_existing`` só entra quando a nova sessão vai mesmo subir.
    Sem isso, um processo sem permissão encerra a sessão que já media.
    """

    command = [
        executable,
        "--output_stdout",
        "--exclude_dropped",
        "--no_console_stats",
    ]
    if stop_existing:
        command.append("--stop_existing_session")
    return command


class _Pushback(io.BufferedIOBase):
    """Devolve os bytes já lidos e depois segue o pipe."""

    def __init__(self, prefix: bytes, raw: BinaryIO):
        self._prefix = bytes(prefix)
        self._raw = raw

    def readable(self) -> bool:
        return True

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            data = self._prefix + (self._raw.read() or b"")
            self._prefix = b""
            return data
        if not self._prefix:
            return self._raw.read(size) or b""
        take = self._prefix[:size]
        self._prefix = self._prefix[size:]
        if len(take) < size:
            take += self._raw.read(size - len(take)) or b""
        return take

    def read1(self, size: int = -1) -> bytes:
        return self.read(size)


def open_presentmon_stdout(stream: BinaryIO) -> io.TextIOBase:
    """Lê o CSV. O PresentMon 2 no Windows manda UTF-16; sem BOM, vale UTF-8."""

    prefix = stream.read(2) or b""
    if prefix == b"\xff\xfe":
        return io.TextIOWrapper(stream, encoding="utf-16-le", errors="replace", newline="")
    if prefix == b"\xfe\xff":
        return io.TextIOWrapper(stream, encoding="utf-16-be", errors="replace", newline="")
    if len(prefix) == 2 and prefix[1] == 0:
        encoding = "utf-16-le"
    elif len(prefix) == 2 and prefix[0] == 0:
        encoding = "utf-16-be"
    else:
        encoding = "utf-8"
    return io.TextIOWrapper(_Pushback(prefix, stream), encoding=encoding, errors="replace", newline="")


def iter_presentmon_lines(stream: BinaryIO) -> Iterator[str]:
    text = open_presentmon_stdout(stream)
    for line in text:
        yield line


def format_datagram(frame: dict) -> bytes:
    """JSON de uma linha, as três chaves e nada mais, sem espaços."""

    return (
        f'{{"pid":{int(frame["pid"])},"seq":{int(frame["seq"])},"t_ns":{int(frame["t_ns"])}}}'
    ).encode("ascii")


class PresentMonBridge:
    """Uma linha de CSV vira um quadro, ou None quando a linha não entra."""

    def __init__(self, process_name: str | None = None, qpc_frequency: int = 10_000_000):
        self.process_name = process_name.strip().lower() if process_name else None
        self.qpc_frequency = int(qpc_frequency)
        self._header: list[str] | None = None
        self._seq: dict[int, int] = {}
        self._last_t: dict[int, int] = {}
        self._names: dict[int, str] = {}

    def feed_line(self, line: str):
        text = line.strip()
        if not text:
            return None
        if self._header is None:
            self._header = [name.strip() for name in next(csv.reader([text]))]
            return None
        values = next(csv.reader([text]))
        record = {
            name: values[index] if index < len(values) else ""
            for index, name in enumerate(self._header)
        }
        return self._frame_from(record)

    def application(self, pid: int) -> str:
        """Executável do ``pid`` de um quadro já devolvido."""
        return self._names.get(pid, "")

    def _allowed(self, application: str) -> bool:
        name = _executable(application)
        if self.process_name:
            wanted = self.process_name
            if not wanted.endswith(".exe"):
                wanted = f"{wanted}.exe"
            return name == wanted
        return name not in _DESKTOP and name != ""

    def _frame_from(self, record: dict):
        if not self._allowed(record.get("Application", "")):
            return None
        dropped = record.get("Dropped", "0").strip().lower()
        if dropped in {"1", "true"}:
            return None
        displayed = record.get("DisplayedTime", "").strip()
        if displayed.upper() == "NA":
            return None
        try:
            pid = int(float(record["ProcessID"]))
        except (KeyError, ValueError):
            return None
        t_ns = self._timestamp_ns(record)
        if t_ns is None or t_ns < 0:
            return None
        last = self._last_t.get(pid)
        if last is not None and t_ns <= last:
            return None
        seq = self._seq.get(pid, 0) + 1
        self._seq[pid] = seq
        self._last_t[pid] = t_ns
        self._names[pid] = _executable(record.get("Application", ""))
        return {"pid": pid, "seq": seq, "t_ns": t_ns}

    def _millis_to_ns(self, record: dict, key: str):
        text = record.get(key, "").strip()
        if not text or text.upper() == "NA":
            return None
        try:
            return int(round(float(text) * 1_000_000))
        except ValueError:
            return None

    def _timestamp_ns(self, record: dict):
        seconds = record.get("TimeInSeconds", "").strip()
        if seconds and seconds.upper() != "NA":
            try:
                return int(round(float(seconds) * 1_000_000_000))
            except ValueError:
                return None
        # PresentMon 2.6 nomeia o instante em milissegundos, não em segundos nem em QPC.
        for key in ("TimeInMs", "CPUStartTimeInMs"):
            nanos = self._millis_to_ns(record, key)
            if nanos is not None:
                return nanos
        qpc = record.get("CPUStartQPC", "").strip()
        if not qpc or qpc.upper() == "NA" or self.qpc_frequency <= 0:
            return None
        try:
            ticks = int(float(qpc))
        except ValueError:
            return None
        return ticks * 1_000_000_000 // self.qpc_frequency
