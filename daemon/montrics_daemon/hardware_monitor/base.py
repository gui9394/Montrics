from dataclasses import asdict, is_dataclass
from typing import Any, Dict, Optional


class TelemetryProvider:
    """Contrato único de coleta: fonte de polling ou de eventos.

    A dataclass de telemetria é injetada no construtor e `schema()` expõe o
    payload canônico zerado, que é a forma publicada antes da primeira amostra
    e após expiração. Instanciar esta classe diretamente cria o provedor nulo:
    `read()` devolve `None` e o monitor reporta indisponibilidade.
    """

    def __init__(self, telemetry_type: type) -> None:
        if not (isinstance(telemetry_type, type) and is_dataclass(telemetry_type)):
            raise TypeError(
                f"telemetry_type must be a dataclass type, got {telemetry_type!r}"
            )
        self._telemetry_type = telemetry_type

    def schema(self) -> Dict[str, Any]:
        """Payload canônico zerado, com as mesmas chaves e tipos de uma amostra."""
        return asdict(self._telemetry_type())

    def open(self) -> None:
        """Inicializa a fonte (no-op para provedores de polling)."""

    def read(self) -> Optional[Any]:
        """Retorna uma amostra; pode bloquear. None = nenhuma amostra nesta tentativa."""
        return None

    def close(self) -> None:
        """Libera recursos da fonte (no-op para provedores de polling)."""
