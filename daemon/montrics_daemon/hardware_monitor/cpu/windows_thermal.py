"""Temperatura de CPU no Windows quando o psutil não tem sensor.

ACPI entrega décimos de Kelvin. O contador PDH entrega Kelvin. Os dois faltam
em vários desktops: aí o resultado é 0, sem driver de kernel.
"""

import logging
import os
import subprocess
import time

logger = logging.getLogger("montrics_daemon.hardware_monitor.cpu.windows_thermal")

_CPU_TOKENS = ("cpu", "package", "core", "tctl", "tdie")
_cache_until = 0.0
_cache_value = 0
_warned = False
_acpi_checked = False
_acpi_rows: list[tuple[str, int]] = []


def celsius_from_acpi_tenths(raw: int):
    """Converte ``CurrentTemperature`` (décimos de Kelvin) para °C, ou None."""

    if type(raw) is not int:
        return None
    return _plausible((raw / 10.0) - 273.15)


def celsius_from_kelvin(raw: float):
    """Converte Kelvin (contador Thermal Zone Information) para °C, ou None."""

    try:
        kelvin = float(raw)
    except (TypeError, ValueError):
        return None
    return _plausible(kelvin - 273.15)


def _plausible(celsius: float):
    if celsius != celsius:
        return None
    rounded = int(round(celsius))
    if rounded < 1 or rounded > 125:
        return None
    return rounded


def _looks_like_cpu(name: str) -> bool:
    lowered = name.lower()
    return any(token in lowered for token in _CPU_TOKENS)


def choose_cpu_celsius(readings: list[tuple[str, int]]) -> int:
    """Prefere zona com nome de CPU. Sem isso, usa a mais quente. Vazio → 0."""

    if not readings:
        return 0
    cpuish = [temp for name, temp in readings if _looks_like_cpu(name)]
    pool = cpuish or [temp for _, temp in readings]
    return max(pool)


def query_acpi_tenths() -> list[tuple[str, int]]:
    """Instâncias de ``MSAcpi_ThermalZoneTemperature``. Vazio fora do Windows."""

    if os.name != "nt":
        return []
    script = (
        "Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature "
        "-ErrorAction SilentlyContinue | ForEach-Object { "
        "'{0}`t{1}' -f $_.InstanceName, $_.CurrentTemperature }"
    )
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    rows: list[tuple[str, int]] = []
    for line in completed.stdout.splitlines():
        if "\t" not in line:
            continue
        name, raw = line.split("\t", 1)
        try:
            rows.append((name.strip(), int(float(raw.strip()))))
        except ValueError:
            continue
    return rows


def query_thermal_kelvin() -> list[tuple[str, float]]:
    """Contador ``\\Thermal Zone Information(*)\\Temperature``, em Kelvin."""

    if os.name != "nt":
        return []
    try:
        from ..win_pdh import sample_counter

        return sample_counter(r"\Thermal Zone Information(*)\Temperature")
    except OSError:
        return []


def _readings_from_kelvin(rows: list[tuple[str, float]]) -> list[tuple[str, int]]:
    readings: list[tuple[str, int]] = []
    for name, raw in rows:
        celsius = celsius_from_kelvin(raw)
        if celsius is not None:
            readings.append((name, celsius))
    return readings


def _readings_from_acpi(rows: list[tuple[str, int]]) -> list[tuple[str, int]]:
    readings: list[tuple[str, int]] = []
    for name, raw in rows:
        celsius = celsius_from_acpi_tenths(raw)
        if celsius is not None:
            readings.append((name, celsius))
    return readings


def _read_once() -> tuple[int, str]:
    """Devolve ``(celsius, origem)``. A origem define por quanto tempo o valor fica em cache."""

    global _acpi_checked, _acpi_rows
    pdh_readings = _readings_from_kelvin(query_thermal_kelvin())
    if pdh_readings:
        return choose_cpu_celsius(pdh_readings), "pdh"
    if not _acpi_checked:
        _acpi_checked = True
        _acpi_rows = query_acpi_tenths()
    elif _acpi_rows:
        _acpi_rows = query_acpi_tenths()
    acpi_readings = _readings_from_acpi(_acpi_rows)
    if acpi_readings:
        return choose_cpu_celsius(acpi_readings), "acpi"
    return 0, "none"


def read_windows_cpu_celsius() -> int:
    """°C da zona térmica. 0 se o Windows não expõe sensor."""

    global _cache_until, _cache_value, _warned
    now = time.monotonic()
    if now < _cache_until:
        return _cache_value
    value, source = _read_once()
    _cache_value = value
    if source == "acpi":
        ttl = 30.0
    elif source == "none":
        ttl = 60.0
    else:
        ttl = 5.0
    _cache_until = now + ttl
    if value == 0 and not _warned:
        _warned = True
        logger.warning("Windows não expôs sensor de CPU; temp permanece 0.")
    return value
