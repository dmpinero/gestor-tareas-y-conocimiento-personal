"""Mensajes de los errores de los servicios, comunes a todas las capas."""

from gestor_tareas.dominio.excepciones import EntidadNoEncontradaError, NombreDuplicadoError


def servicio_no_encontrado(id_servicio: int) -> EntidadNoEncontradaError:  # noqa: ARG001
    return EntidadNoEncontradaError("Servicio no encontrado")


def servicio_duplicado() -> NombreDuplicadoError:
    return NombreDuplicadoError("Ya existe un servicio con ese cliente y nombre.")
