"""Mensajes de los errores de las CPOs y sus consumos, comunes a todas las capas."""

from gestor_tareas.dominio.excepciones import (
    AsociacionInvalidaError,
    EntidadConDependenciasError,
    EntidadNoEncontradaError,
    NombreDuplicadoError,
)


def cpo_no_encontrada(id_cpo: int) -> EntidadNoEncontradaError:  # noqa: ARG001
    return EntidadNoEncontradaError("CPO no encontrada")


def consumo_no_encontrado(id_consumo: int) -> EntidadNoEncontradaError:  # noqa: ARG001
    return EntidadNoEncontradaError("Consumo no encontrado")


def cpo_duplicada() -> NombreDuplicadoError:
    return NombreDuplicadoError("Ya existe una CPO con ese código.")


def consumo_duplicado() -> NombreDuplicadoError:
    return NombreDuplicadoError("Ya hay un consumo de esa persona en ese mes para esta CPO.")


def personas_no_asociadas_al_servicio() -> AsociacionInvalidaError:
    return AsociacionInvalidaError("Las personas de la CPO deben estar asociadas a su servicio.")


def persona_no_asociada_a_la_cpo() -> AsociacionInvalidaError:
    return AsociacionInvalidaError("La persona no está asociada a la CPO.")


def persona_con_consumos_en_la_cpo() -> EntidadConDependenciasError:
    return EntidadConDependenciasError("La persona tiene consumos en esta CPO.")


def consumo_pendiente_no_encontrado(id_pendiente: int) -> EntidadNoEncontradaError:  # noqa: ARG001
    return EntidadNoEncontradaError("Consumo pendiente no encontrado")


def consumo_pendiente_duplicado() -> NombreDuplicadoError:
    return NombreDuplicadoError("Ya hay horas pendientes de CPO de esa persona en ese mes.")


def persona_no_asociada_al_servicio() -> AsociacionInvalidaError:
    return AsociacionInvalidaError("La persona no está asociada al servicio.")
