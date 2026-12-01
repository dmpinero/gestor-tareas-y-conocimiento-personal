from gestor_tareas.aplicacion.reintentos import reintentar_si_hay_conflicto
from gestor_tareas.dominio.persona.entidades import Persona
from gestor_tareas.dominio.persona.repositorio import RepositorioGestionPersonas


class _CasoDeUsoGestionPersonas:
    def __init__(self, repositorio: RepositorioGestionPersonas) -> None:
        self._repositorio = repositorio


class CrearPersona(_CasoDeUsoGestionPersonas):
    """Da de alta una persona en el catálogo; el nombre no puede repetirse (sin
    mayúsculas)."""

    def ejecutar(self, nombre: str) -> Persona:
        return reintentar_si_hay_conflicto(lambda: self._repositorio.crear(nombre))


class RenombrarPersona(_CasoDeUsoGestionPersonas):
    def ejecutar(self, id_persona: int, nombre: str) -> Persona:
        return reintentar_si_hay_conflicto(lambda: self._repositorio.renombrar(id_persona, nombre))


class EliminarPersona(_CasoDeUsoGestionPersonas):
    """Elimina la persona si no está en uso."""

    def ejecutar(self, id_persona: int) -> None:
        reintentar_si_hay_conflicto(lambda: self._repositorio.eliminar(id_persona))
