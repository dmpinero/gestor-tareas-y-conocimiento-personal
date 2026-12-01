from datetime import datetime

from gestor_tareas.aplicacion.reintentos import reintentar_si_hay_conflicto
from gestor_tareas.dominio.excepciones import EntidadNoEncontradaError
from gestor_tareas.dominio.tarea.entidades import Tarea
from gestor_tareas.dominio.tarea.repositorio import RepositorioTareas


class CambiarVencimiento:
    """Cambia solo la fecha de vencimiento de una tarea existente (p. ej. al
    arrastrarla a otro día en el calendario); el resto de sus datos se conserva.
    Lanza VencimientoAnteriorACreacionError si la fecha es anterior a la de
    creación y EntidadNoEncontradaError si la tarea no existe."""

    def __init__(self, repositorio: RepositorioTareas) -> None:
        self._repositorio = repositorio

    def ejecutar(self, id_tarea: int, fecha_vencimiento: datetime) -> Tarea:
        def guardar() -> Tarea:
            tarea = self._repositorio.cambiar_vencimiento(id_tarea, fecha_vencimiento)
            if tarea is None:
                raise EntidadNoEncontradaError(f"No existe la tarea con id {id_tarea}")
            return tarea

        # Si choca con otra petición simultánea sobre la misma tarea, se repite.
        return reintentar_si_hay_conflicto(guardar)
