from typing import Protocol

from gestor_tareas.dominio.persona.entidades import Persona


class RepositorioPersonas(Protocol):
    """Puerto de persistencia para el catálogo de personas."""

    def listar(self) -> list[Persona]:
        """Devuelve todas las personas ordenadas por nombre sin distinguir mayúsculas."""
        ...

    def obtener_o_crear(self, nombres: list[str]) -> list[Persona]:
        """Devuelve, en el mismo orden, la persona de cada nombre.

        Reutiliza la que ya exista con ese nombre sin distinguir mayúsculas
        (conservando su grafía) y da de alta las que falten. No confirma la
        transacción: lo hace el repositorio que guarda la tarea.
        """
        ...


class RepositorioGestionPersonas(Protocol):
    """Puerto de persistencia para gestionar el catálogo de personas. Cada operación
    confirma su transacción."""

    def crear(self, nombre: str) -> Persona:
        """Da de alta una persona. ``NombreDuplicadoError`` si ya existe ese nombre sin
        distinguir mayúsculas."""
        ...

    def renombrar(self, id_persona: int, nombre: str) -> Persona:
        """Cambia el nombre. ``EntidadNoEncontradaError`` si no existe y
        ``NombreDuplicadoError`` si otra persona ya tiene ese nombre."""
        ...

    def eliminar(self, id_persona: int) -> None:
        """Borra la persona. ``EntidadNoEncontradaError`` si no existe y
        ``EntidadConDependenciasError`` si está en uso (tareas, subtareas, servicios,
        CPOs o consumos)."""
        ...
