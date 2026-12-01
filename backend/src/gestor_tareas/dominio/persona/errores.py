"""Mensajes de los errores de la gestión de personas, comunes a todas las capas."""

from gestor_tareas.dominio.excepciones import (
    EntidadConDependenciasError,
    EntidadNoEncontradaError,
    NombreDuplicadoError,
)


def persona_no_encontrada(id_persona: int) -> EntidadNoEncontradaError:  # noqa: ARG001
    return EntidadNoEncontradaError("Persona no encontrada")


def persona_duplicada(nombre: str) -> NombreDuplicadoError:  # noqa: ARG001
    return NombreDuplicadoError("Ya existe una persona con ese nombre.")


def persona_en_uso() -> EntidadConDependenciasError:
    """Tiene tareas o subtareas asignadas, servicios, CPOs o consumos."""
    return EntidadConDependenciasError("La persona está en uso y no puede eliminarse.")
