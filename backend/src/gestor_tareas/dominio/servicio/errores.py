"""Mensajes de los errores de los servicios, comunes a todas las capas."""

from gestor_tareas.dominio.excepciones import (
    EntidadConDependenciasError,
    EntidadNoEncontradaError,
    NombreDuplicadoError,
)


def servicio_no_encontrado(id_servicio: int) -> EntidadNoEncontradaError:  # noqa: ARG001
    return EntidadNoEncontradaError("Servicio no encontrado")


def servicio_duplicado() -> NombreDuplicadoError:
    return NombreDuplicadoError("Ya existe un servicio con ese cliente y nombre.")


def servicio_con_cpos() -> EntidadConDependenciasError:
    return EntidadConDependenciasError("El servicio tiene CPOs y no puede eliminarse.")


def persona_con_cpos_del_servicio() -> EntidadConDependenciasError:
    return EntidadConDependenciasError("La persona tiene CPOs de este servicio.")
