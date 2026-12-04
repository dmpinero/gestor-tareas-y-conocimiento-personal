from datetime import datetime
from typing import Protocol

from gestor_tareas.dominio.gantt.entidades import (
    ContenidoGantt,
    DiagramaGantt,
    ResumenDiagramaGantt,
)


class RepositorioDiagramasGantt(Protocol):
    """Puerto de persistencia de los diagramas de Gantt."""

    def listar(self) -> list[ResumenDiagramaGantt]:
        """Devuelve todos los diagramas en el orden de ``ordenar_diagramas``."""
        ...

    def obtener(self, id_diagrama: int) -> DiagramaGantt:
        """Devuelve el diagrama con sus tareas (en su orden guardado) y sus enlaces.
        ``EntidadNoEncontradaError`` si no existe."""
        ...

    def crear(self, nombre: str, descripcion: str | None, ahora: datetime) -> DiagramaGantt:
        """Da de alta un diagrama sin tareas y confirma. ``NombreDuplicadoError`` si ya
        existe otro con ese nombre sin distinguir mayúsculas."""
        ...

    def actualizar(
        self, id_diagrama: int, nombre: str, descripcion: str | None, ahora: datetime
    ) -> DiagramaGantt:
        """Cambia el nombre y la descripción, marca la modificación y confirma.
        ``EntidadNoEncontradaError`` si no existe y ``NombreDuplicadoError`` si otro
        diagrama ya tiene ese nombre."""
        ...

    def eliminar(self, id_diagrama: int) -> None:
        """Borra el diagrama con sus tareas y enlaces y confirma.
        ``EntidadNoEncontradaError`` si no existe."""
        ...

    def reemplazar_contenido(
        self, id_diagrama: int, contenido: ContenidoGantt, ahora: datetime
    ) -> DiagramaGantt:
        """Reemplaza todas las tareas y enlaces por los del contenido (ya validado) en
        una transacción, cambia los colores si el contenido los trae, marca la
        modificación, confirma y devuelve el diagrama con los ids nuevos.
        ``EntidadNoEncontradaError`` si no existe."""
        ...
