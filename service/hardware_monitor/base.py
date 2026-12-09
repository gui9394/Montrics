from abc import ABC, abstractmethod
from typing import Any, Dict


class TelemetryProvider(ABC):
    """Contrato puro de coleta de telemetria em unidades canônicas prontas para o payload."""

    @abstractmethod
    def collect(self) -> Dict[str, Any]:
        """Coleta e retorna um dicionário com as métricas atuais do provedor."""

    @abstractmethod
    def zero_payload(self) -> Dict[str, Any]:
        """Retorna um dicionário zerado compatível com o schema deste provedor."""
