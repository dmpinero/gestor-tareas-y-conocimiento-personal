import unicodedata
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


def _clave_orden(texto: str) -> str:
    """Texto sin mayúsculas ni acentos: el mismo orden que usa el frontend
    (``localeCompare`` con sensibilidad ``base``)."""
    descompuesto = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def ordenar_servicios(servicios: Iterable[Servicio]) -> list[Servicio]:
    """Ordena por cliente y después por nombre, sin distinguir mayúsculas ni acentos;
    la grafía y, por último, el id desempatan."""
    return sorted(
        servicios,
        key=lambda s: (
            _clave_orden(s.cliente),
            _clave_orden(s.nombre),
            s.cliente,
            s.nombre,
            s.id,
        ),
    )
