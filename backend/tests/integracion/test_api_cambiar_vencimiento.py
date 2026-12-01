"""API del cambio de solo la fecha de vencimiento de una tarea
(``PATCH /tareas/{id}/vencimiento``), que usa el calendario al arrastrar una tarea
a otro día: el resto de datos de la tarea no cambia."""

import pytest
from fastapi.testclient import TestClient

from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from gestor_tareas.main import crear_aplicacion
from tests.integracion.tablas import vaciar_tablas

_TAREAS = "/api/v1/tareas"
_TAREA = {
    "nombre": "Migración portal",
    "prioridad": 2,
    "descripcion": "Pasar el portal a la nube",
    "fecha_creacion": "2026-11-10T09:00:00",
    "fecha_vencimiento": "2026-12-01T10:00:00",
    "etiquetas": ["Backend"],
    "asignados": ["Ana"],
}


@pytest.fixture
def cliente() -> TestClient:
    sesion = FabricaSesiones()
    try:
        vaciar_tablas(sesion)
    finally:
        sesion.close()
    return TestClient(crear_aplicacion())


def _crear(cliente: TestClient) -> dict:
    respuesta = cliente.post(_TAREAS, json=_TAREA)
    assert respuesta.status_code == 201, respuesta.text
    creada = respuesta.json()
    sub = cliente.post(f"{_TAREAS}/{creada['id']}/subtareas", json={"nombre": "Índice"})
    assert sub.status_code == 201, sub.text
    return sub.json()


def _leer(cliente: TestClient, id_tarea: int) -> dict:
    return next(t for t in cliente.get(_TAREAS).json() if t["id"] == id_tarea)


def test_cambia_solo_la_fecha_de_vencimiento(cliente: TestClient) -> None:
    antes = _crear(cliente)

    respuesta = cliente.patch(
        f"{_TAREAS}/{antes['id']}/vencimiento", json={"fecha_vencimiento": "2026-12-04T10:00:00"}
    )

    assert respuesta.status_code == 200, respuesta.text
    esperado = {**antes, "fecha_vencimiento": "2026-12-04T10:00:00"}
    assert respuesta.json() == esperado
    assert _leer(cliente, antes["id"]) == esperado


def test_una_fecha_anterior_a_la_creacion_da_422_y_no_cambia_nada(cliente: TestClient) -> None:
    antes = _crear(cliente)

    respuesta = cliente.patch(
        f"{_TAREAS}/{antes['id']}/vencimiento", json={"fecha_vencimiento": "2026-11-09T10:00:00"}
    )

    assert respuesta.status_code == 422
    assert respuesta.json()["detalle"] == (
        "La fecha de vencimiento no puede ser anterior a la fecha de creación."
    )
    assert _leer(cliente, antes["id"]) == antes


@pytest.mark.parametrize(
    "cuerpo", [{}, {"fecha_vencimiento": None}, {"fecha_vencimiento": "04/12/2026 10:00"}]
)
def test_un_cuerpo_invalido_da_422(cliente: TestClient, cuerpo: dict) -> None:
    antes = _crear(cliente)

    respuesta = cliente.patch(f"{_TAREAS}/{antes['id']}/vencimiento", json=cuerpo)

    assert respuesta.status_code == 422
    assert _leer(cliente, antes["id"]) == antes


def test_una_tarea_inexistente_da_404(cliente: TestClient) -> None:
    respuesta = cliente.patch(
        f"{_TAREAS}/999/vencimiento", json={"fecha_vencimiento": "2026-12-04T10:00:00"}
    )

    assert respuesta.status_code == 404
