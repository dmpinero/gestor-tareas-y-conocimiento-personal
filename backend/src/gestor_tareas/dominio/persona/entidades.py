from collections.abc import Iterable
from dataclasses import dataclass

from gestor_tareas.dominio.nombres_catalogo import clave_sin_mayusculas_ni_acentos

# Nombre y dos apellidos en un solo campo.
LONGITUD_MAXIMA_NOMBRE_PERSONA = 100


@dataclass(frozen=True)
class Persona:
    """Persona a la que se asignan tareas, que se asocia a servicios y CPOs: solo un
    nombre (con los apellidos), sin email ni acceso.

    Forma parte de un catálogo compartido; el nombre es único sin distinguir
    mayúsculas.
    """

    id: int
    nombre: str


def ordenar_personas(personas: Iterable[Persona]) -> list[Persona]:
    """Ordena por nombre sin distinguir mayúsculas ni acentos; la grafía y, por último,
    el id desempatan."""
    return sorted(
        personas, key=lambda p: (clave_sin_mayusculas_ni_acentos(p.nombre), p.nombre, p.id)
    )
