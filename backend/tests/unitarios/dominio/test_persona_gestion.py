"""Mensajes de los errores de la gestión de personas y de las personas y CPOs de los
servicios."""

from gestor_tareas.dominio.excepciones import (
    EntidadConDependenciasError,
    EntidadNoEncontradaError,
    NombreDuplicadoError,
)
from gestor_tareas.dominio.persona.entidades import LONGITUD_MAXIMA_NOMBRE_PERSONA
from gestor_tareas.dominio.persona.errores import (
    persona_duplicada,
    persona_en_uso,
    persona_no_encontrada,
)
from gestor_tareas.dominio.servicio.errores import persona_con_cpos_del_servicio, servicio_con_cpos


def test_el_nombre_tiene_como_mucho_100_caracteres() -> None:
    assert LONGITUD_MAXIMA_NOMBRE_PERSONA == 100


def test_mensajes_de_los_errores() -> None:
    casos = [
        (persona_no_encontrada(1), EntidadNoEncontradaError, "Persona no encontrada"),
        (persona_duplicada("Ana"), NombreDuplicadoError, "Ya existe una persona con ese nombre."),
        (
            persona_en_uso(),
            EntidadConDependenciasError,
            "La persona está en uso y no puede eliminarse.",
        ),
        (
            persona_con_cpos_del_servicio(),
            EntidadConDependenciasError,
            "La persona tiene CPOs de este servicio.",
        ),
        (
            servicio_con_cpos(),
            EntidadConDependenciasError,
            "El servicio tiene CPOs y no puede eliminarse.",
        ),
    ]

    for error, tipo, mensaje in casos:
        assert isinstance(error, tipo)
        assert str(error) == mensaje
