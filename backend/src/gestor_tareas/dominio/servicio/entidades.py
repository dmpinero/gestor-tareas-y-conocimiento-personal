from collections.abc import Iterable
from dataclasses import dataclass

LONGITUD_MAXIMA_CLIENTE = 200
LONGITUD_MAXIMA_NOMBRE = 200


@dataclass(frozen=True)
class Servicio:
    """Servicio creado por el usuario, identificado por su cliente y su nombre. No
    puede haber dos con el mismo cliente y nombre (sin distinguir mayúsculas)."""

    id: int
    cliente: str
    nombre: str


def ordenar_servicios(servicios: Iterable[Servicio]) -> list[Servicio]:
    """Ordena por cliente y después por nombre, sin distinguir mayúsculas; la grafía
    y, por último, el id desempatan."""
    return sorted(
        servicios,
        key=lambda s: (s.cliente.casefold(), s.nombre.casefold(), s.cliente, s.nombre, s.id),
    )
