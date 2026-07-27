import psutil
from .base_provider import CpuProvider, CpuTelemetry

class LinuxCPUProvider(CpuProvider):
    """
    Linux provider using psutil for CPU/RAM.
    """
    def __init__(self):
        # Initialize cpu_percent to avoid 0.0 on first call
        psutil.cpu_percent(interval=None)

    def get_telemetry(self) -> CpuTelemetry:
        use = int(psutil.cpu_percent(interval=None))

        clock = 0
        try:
            cpu_freqs = psutil.cpu_freq()
            if cpu_freqs:
                clock = int(cpu_freqs.current)
        except Exception:
            pass

        temp = 0
        try:
            temps = psutil.sensors_temperatures()
            for name, entries in temps.items():
                if name in ('coretemp', 'k10temp', 'zenpower', 'nct6775'):
                    if entries:
                        temp = int(entries[0].current)
                        break
        except Exception:
            pass

        ram_bytes = 0
        try:
            ram_info = psutil.virtual_memory()
            ram_bytes = ram_info.used
        except Exception:
            pass

        return CpuTelemetry(
            cpu_use=use,
            cpu_clock=clock,
            cpu_temp=temp,
            ram_bytes=ram_bytes
        )


