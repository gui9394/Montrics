from abc import ABC, abstractmethod
from dataclasses import is_dataclass
from typing import Any, ClassVar, Generic, Optional, TypeVar

T = TypeVar("T")


class TelemetryProvider(ABC, Generic[T]):
    """Contrato único de coleta: fonte de polling ou de eventos."""

    telemetry_type: ClassVar[type]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        telemetry_type = getattr(cls, "telemetry_type", None)
        if telemetry_type is not None and not (
            isinstance(telemetry_type, type) and is_dataclass(telemetry_type)
        ):
            raise TypeError(
                f"telemetry_type of {cls.__name__} must be a dataclass type, "
                f"got {telemetry_type!r}"
            )

    def open(self) -> None:
        """Inicializa a fonte (no-op para provedores de polling)."""

    @abstractmethod
    def acquire(self) -> Optional[T]:
        """Retorna uma amostra; pode bloquear. None = nenhuma amostra nesta tentativa."""

    def close(self) -> None:
        """Libera recursos da fonte (no-op para provedores de polling)."""


class NullTelemetryProvider(TelemetryProvider):
    """Provedor nulo concreto: instancia o tipo de telemetria informado."""

    def __init__(self, telemetry_type: type) -> None:
        self.telemetry_type = telemetry_type

    def acquire(self):
        return self.telemetry_type()
