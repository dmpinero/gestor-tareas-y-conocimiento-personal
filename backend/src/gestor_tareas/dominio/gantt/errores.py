"""Mensajes de los errores de los diagramas de Gantt, comunes a todas las capas."""

from gestor_tareas.dominio.excepciones import (
    ContenidoGanttInvalidoError,
    EntidadNoEncontradaError,
    NombreDuplicadoError,
)


def diagrama_no_encontrado(id_diagrama: int) -> EntidadNoEncontradaError:  # noqa: ARG001
    return EntidadNoEncontradaError("Diagrama no encontrado")


def diagrama_duplicado() -> NombreDuplicadoError:
    return NombreDuplicadoError("Ya existe un diagrama con ese nombre.")


def claves_repetidas() -> ContenidoGanttInvalidoError:
    return ContenidoGanttInvalidoError("Las claves de las tareas deben ser únicas.")


def tarea_que_termina_antes_de_empezar(texto: str) -> ContenidoGanttInvalidoError:
    return ContenidoGanttInvalidoError(f"La tarea «{texto}» termina antes de empezar.")


def hito_de_varios_dias(texto: str) -> ContenidoGanttInvalidoError:
    return ContenidoGanttInvalidoError(f"El hito «{texto}» debe empezar y terminar el mismo día.")


def padre_inexistente(texto: str) -> ContenidoGanttInvalidoError:
    return ContenidoGanttInvalidoError(f"La tarea «{texto}» tiene un padre que no existe.")


def padres_en_ciclo() -> ContenidoGanttInvalidoError:
    return ContenidoGanttInvalidoError(
        "Las tareas no pueden ser padres de sí mismas ni formar ciclos."
    )


def enlace_a_tarea_inexistente() -> ContenidoGanttInvalidoError:
    return ContenidoGanttInvalidoError("Un enlace apunta a una tarea que no existe.")


def enlace_consigo_misma() -> ContenidoGanttInvalidoError:
    return ContenidoGanttInvalidoError("Un enlace no puede unir una tarea consigo misma.")


def enlaces_repetidos() -> ContenidoGanttInvalidoError:
    return ContenidoGanttInvalidoError("Hay enlaces repetidos.")
