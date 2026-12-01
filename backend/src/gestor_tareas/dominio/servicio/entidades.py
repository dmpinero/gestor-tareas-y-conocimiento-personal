from collections.abc import Iterable
from dataclasses import dataclass

from gestor_tareas.dominio.nombres_catalogo import clave_sin_mayusculas_ni_acentos

LONGITUD_MAXIMA_CLIENTE = 200
LONGITUD_MAXIMA_NOMBRE = 200


@dataclass(frozen=True)
class Servicio:
    """Servicio creado por el usuario, identificado por su cliente y su nombre. No
    puede haber dos con el mismo cliente y nombre (sin distinguir mayúsculas)."""

    id: int
    cliente: str
    nombre: str


_clave_orden = clave_sin_mayusculas_ni_acentos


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
