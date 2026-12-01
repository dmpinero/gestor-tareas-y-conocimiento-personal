"""Cambiar solo la fecha de vencimiento de una tarea (p. ej. al arrastrarla en el
calendario): el resto de sus datos se conserva."""

from datetime import datetime

import pytest

from gestor_tareas.aplicacion.tarea.cambiar_vencimiento import CambiarVencimiento
from gestor_tareas.dominio.excepciones import (
    EntidadNoEncontradaError,
    VencimientoAnteriorACreacionError,
)
from gestor_tareas.dominio.tarea.entidades import Subtarea, Tarea
from tests.unitarios.aplicacion.dobles import RepositorioTareasFalso

_CREACION = datetime(2026, 11, 9, 10, 30, 0)


def _repositorio_con_tarea() -> tuple[RepositorioTareasFalso, Tarea]:
    repositorio = RepositorioTareasFalso()
    tarea = repositorio.crear(
        Tarea(
            nombre="Preparar informe",
            prioridad=2,
            descripcion="Informe trimestral",
            fecha_creacion=_CREACION,
            fecha_vencimiento=datetime(2026, 11, 20, 18, 0, 0),
            subtareas=[Subtarea(nombre="Índice")],
        )
    )
    return repositorio, tarea


def test_cambia_la_fecha_y_conserva_el_resto() -> None:
    repositorio, tarea = _repositorio_con_tarea()
    assert tarea.id is not None

    cambiada = CambiarVencimiento(repositorio).ejecutar(tarea.id, datetime(2026, 11, 25, 18, 0, 0))

    assert cambiada.fecha_vencimiento == datetime(2026, 11, 25, 18, 0, 0)
    assert cambiada.nombre == "Preparar informe"
    assert cambiada.prioridad == 2
    assert [s.nombre for s in cambiada.subtareas] == ["Índice"]
    guardada = repositorio.obtener_por_id(tarea.id)
    assert guardada is not None
    assert guardada.fecha_vencimiento == datetime(2026, 11, 25, 18, 0, 0)


def test_una_fecha_anterior_a_la_creacion_se_rechaza_sin_cambiar_nada() -> None:
    repositorio, tarea = _repositorio_con_tarea()
    assert tarea.id is not None

    with pytest.raises(VencimientoAnteriorACreacionError):
        CambiarVencimiento(repositorio).ejecutar(tarea.id, datetime(2026, 11, 8, 18, 0, 0))

    guardada = repositorio.obtener_por_id(tarea.id)
    assert guardada is not None
    assert guardada.fecha_vencimiento == datetime(2026, 11, 20, 18, 0, 0)


def test_una_tarea_inexistente_lanza_no_encontrada() -> None:
    repositorio, _ = _repositorio_con_tarea()

    with pytest.raises(EntidadNoEncontradaError):
        CambiarVencimiento(repositorio).ejecutar(999, datetime(2026, 11, 25, 18, 0, 0))
