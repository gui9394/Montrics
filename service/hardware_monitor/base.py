from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class TelemetryProvider(ABC):
    """Contrato único de coleta: fonte de polling ou de eventos."""

    def open(self) -> None:
        """Inicializa a fonte (no-op para provedores de polling)."""

    @abstractmethod
    def acquire(self) -> Optional[Dict[str, Any]]:
        """Retorna uma amostra; pode bloquear. None = nenhuma amostra nesta tentativa."""

    def close(self) -> None:
        """Libera recursos da fonte (no-op para provedores de polling)."""

    @abstractmethod
    def zero_payload(self) -> Dict[str, Any]:
        """Retorna um dicionário zerado compatível com o schema deste provedor."""
