from collections.abc import Callable
from datetime import datetime

from gestor_tareas.aplicacion.reintentos import reintentar_si_hay_conflicto
from gestor_tareas.dominio.gantt.entidades import (
    ContenidoGantt,
    DiagramaGantt,
    ResumenDiagramaGantt,
    validar_contenido,
)
from gestor_tareas.dominio.gantt.repositorio import RepositorioDiagramasGantt


def ahora_local() -> datetime:
    """Fecha y hora local sin zona horaria, con precisión de segundos (como la columna
    ``DATETIME`` y el formato ``FechaHoraLocal`` de la API)."""
    return datetime.now().replace(microsecond=0)  # noqa: DTZ005


class _CasoDeUsoDiagramas:
    def __init__(
        self, repositorio: RepositorioDiagramasGantt, ahora: Callable[[], datetime] = ahora_local
    ) -> None:
        self._repositorio = repositorio
        self._ahora = ahora


class ListarDiagramas(_CasoDeUsoDiagramas):
    def ejecutar(self) -> list[ResumenDiagramaGantt]:
        return self._repositorio.listar()


class ObtenerDiagrama(_CasoDeUsoDiagramas):
    def ejecutar(self, id_diagrama: int) -> DiagramaGantt:
        return self._repositorio.obtener(id_diagrama)


class CrearDiagrama(_CasoDeUsoDiagramas):
    """Da de alta un diagrama sin tareas; el nombre no puede repetirse (sin
    mayúsculas)."""

    def ejecutar(self, nombre: str, descripcion: str | None) -> DiagramaGantt:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.crear(nombre, descripcion, self._ahora())
        )


class ActualizarDiagrama(_CasoDeUsoDiagramas):
    """Cambia el nombre y la descripción del diagrama."""

    def ejecutar(self, id_diagrama: int, nombre: str, descripcion: str | None) -> DiagramaGantt:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.actualizar(id_diagrama, nombre, descripcion, self._ahora())
        )


class EliminarDiagrama(_CasoDeUsoDiagramas):
    """Elimina el diagrama con sus tareas y enlaces."""

    def ejecutar(self, id_diagrama: int) -> None:
        reintentar_si_hay_conflicto(lambda: self._repositorio.eliminar(id_diagrama))


class ReemplazarContenidoDiagrama(_CasoDeUsoDiagramas):
    """Reemplaza las tareas y enlaces del diagrama. Si el contenido no cumple las reglas
    (``ContenidoGanttInvalidoError``) no se guarda nada."""

    def ejecutar(self, id_diagrama: int, contenido: ContenidoGantt) -> DiagramaGantt:
        validar_contenido(contenido)
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.reemplazar_contenido(id_diagrama, contenido, self._ahora())
        )
