"""API de la fecha de vencimiento de las subtareas: opcional en el alta y en la
edición (que la sustituye o la vacía), se devuelve con cada subtarea y, al reanudar
la tarea hibernada, se corre lo mismo que la de la tarea."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from gestor_tareas.main import crear_aplicacion
from tests.integracion.tablas import vaciar_tablas

_TAREAS = "/api/v1/tareas"
_TAREA = {
    "nombre": "Mudanza",
    "descripcion": "Cambiar de piso",
    "fecha_creacion": "2026-11-10T09:00:00",
    "fecha_vencimiento": "2026-12-01T10:00:00",
}


@pytest.fixture
def cliente() -> TestClient:
    sesion = FabricaSesiones()
    try:
        vaciar_tablas(sesion)
    finally:
        sesion.close()
    return TestClient(crear_aplicacion())


def _crear_tarea(cliente: TestClient) -> int:
    respuesta = cliente.post(_TAREAS, json=_TAREA)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()["id"]


def _vencimientos_guardados(id_tarea: int) -> list[datetime | None]:
    sesion = FabricaSesiones()
    try:
        filas = sesion.execute(
            text("SELECT fecha_vencimiento FROM subtareas WHERE tarea_id = :t ORDER BY id"),
            {"t": id_tarea},
        ).all()
        return [f.fecha_vencimiento for f in filas]
    finally:
        sesion.close()


def _leer(cliente: TestClient, id_tarea: int) -> dict:
    respuesta = cliente.get(_TAREAS)
    assert respuesta.status_code == 200
    return next(t for t in respuesta.json() if t["id"] == id_tarea)


def test_el_alta_guarda_la_fecha_y_sin_ella_queda_vacia(cliente: TestClient) -> None:
    id_tarea = _crear_tarea(cliente)

    con_fecha = cliente.post(
        f"{_TAREAS}/{id_tarea}/subtareas",
        json={"nombre": "Embalar", "fecha_vencimiento": "2026-12-05T18:00:00"},
    )
    sin_fecha = cliente.post(f"{_TAREAS}/{id_tarea}/subtareas", json={"nombre": "Limpiar"})

    assert con_fecha.status_code == 201, con_fecha.text
    assert con_fecha.json()["subtareas"][0]["fecha_vencimiento"] == "2026-12-05T18:00:00"
    assert sin_fecha.status_code == 201, sin_fecha.text
    assert [s["fecha_vencimiento"] for s in sin_fecha.json()["subtareas"]] == [
        "2026-12-05T18:00:00",
        None,
    ]
    assert _vencimientos_guardados(id_tarea) == [datetime(2026, 12, 5, 18), None]
    assert _leer(cliente, id_tarea)["subtareas"] == sin_fecha.json()["subtareas"]


def test_no_se_valida_contra_las_fechas_de_la_tarea(cliente: TestClient) -> None:
    id_tarea = _crear_tarea(cliente)

    # Anterior a la creación de la tarea y posterior a su vencimiento: se admiten.
    antes = cliente.post(
        f"{_TAREAS}/{id_tarea}/subtareas",
        json={"nombre": "A", "fecha_vencimiento": "2026-01-01T00:00:00"},
    )
    despues = cliente.post(
        f"{_TAREAS}/{id_tarea}/subtareas",
        json={"nombre": "B", "fecha_vencimiento": "2027-06-01T12:00:00"},
    )

    assert antes.status_code == 201, antes.text
    assert despues.status_code == 201, despues.text
    assert _vencimientos_guardados(id_tarea) == [datetime(2026, 1, 1), datetime(2027, 6, 1, 12)]


@pytest.mark.parametrize("fecha", ["2026-12-05", "2026-12-05T18:00:00Z", "mañana"])
def test_una_fecha_mal_formada_da_422_sin_anadir_la_subtarea(
    cliente: TestClient, fecha: str
) -> None:
    id_tarea = _crear_tarea(cliente)

    respuesta = cliente.post(
        f"{_TAREAS}/{id_tarea}/subtareas", json={"nombre": "A", "fecha_vencimiento": fecha}
    )

    assert respuesta.status_code == 422
    assert _vencimientos_guardados(id_tarea) == []


def test_la_edicion_fija_cambia_y_vacia_la_fecha(cliente: TestClient) -> None:
    id_tarea = _crear_tarea(cliente)
    alta = cliente.post(f"{_TAREAS}/{id_tarea}/subtareas", json={"nombre": "Embalar"})
    id_subtarea = alta.json()["subtareas"][0]["id"]
    ruta = f"{_TAREAS}/{id_tarea}/subtareas/{id_subtarea}"

    fijada = cliente.put(
        ruta, json={"nombre": "Embalar", "fecha_vencimiento": "2026-12-05T18:00:00"}
    )
    assert fijada.status_code == 200, fijada.text
    assert fijada.json()["subtareas"][0]["fecha_vencimiento"] == "2026-12-05T18:00:00"
    assert _vencimientos_guardados(id_tarea) == [datetime(2026, 12, 5, 18)]

    cambiada = cliente.put(
        ruta, json={"nombre": "Embalar", "fecha_vencimiento": "2027-01-02T09:30:00"}
    )
    assert cambiada.json()["subtareas"][0]["fecha_vencimiento"] == "2027-01-02T09:30:00"
    assert _vencimientos_guardados(id_tarea) == [datetime(2027, 1, 2, 9, 30)]

    # Reemplazo completo: sin el campo, o con null, se vacía.
    sin_campo = cliente.put(ruta, json={"nombre": "Embalar"})
    assert sin_campo.json()["subtareas"][0]["fecha_vencimiento"] is None
    assert _vencimientos_guardados(id_tarea) == [None]
    cliente.put(ruta, json={"nombre": "Embalar", "fecha_vencimiento": "2027-01-02T09:30:00"})
    con_null = cliente.put(ruta, json={"nombre": "Embalar", "fecha_vencimiento": None})
    assert con_null.json()["subtareas"][0]["fecha_vencimiento"] is None
    assert _vencimientos_guardados(id_tarea) == [None]


def test_marcarla_resuelta_conserva_su_fecha(cliente: TestClient) -> None:
    id_tarea = _crear_tarea(cliente)
    alta = cliente.post(
        f"{_TAREAS}/{id_tarea}/subtareas",
        json={"nombre": "Embalar", "fecha_vencimiento": "2026-12-05T18:00:00"},
    )
    id_subtarea = alta.json()["subtareas"][0]["id"]

    respuesta = cliente.patch(
        f"{_TAREAS}/{id_tarea}/subtareas/{id_subtarea}/resuelta", json={"resuelta": True}
    )

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["subtareas"][0]["fecha_vencimiento"] == "2026-12-05T18:00:00"


def test_reanudar_corre_la_fecha_de_las_subtareas_lo_mismo_que_la_de_la_tarea(
    cliente: TestClient,
) -> None:
    id_tarea = _crear_tarea(cliente)
    cliente.post(
        f"{_TAREAS}/{id_tarea}/subtareas",
        json={"nombre": "Embalar", "fecha_vencimiento": "2026-12-05T18:00:00"},
    )
    cliente.post(f"{_TAREAS}/{id_tarea}/subtareas", json={"nombre": "Limpiar"})
    assert cliente.post(f"{_TAREAS}/{id_tarea}/hibernar").status_code == 200
    # Lleva hibernada tres horas.
    sesion = FabricaSesiones()
    try:
        sesion.execute(
            text("UPDATE tareas SET hibernada_desde = :h WHERE id = :t"),
            {
                "h": (datetime.now(UTC) - timedelta(hours=3)).replace(tzinfo=None, microsecond=0),
                "t": id_tarea,
            },
        )
        sesion.commit()
    finally:
        sesion.close()

    respuesta = cliente.post(f"{_TAREAS}/{id_tarea}/reanudar")

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    desfase = datetime.fromisoformat(cuerpo["fecha_vencimiento"]) - datetime(2026, 12, 1, 10)
    assert desfase >= timedelta(hours=3)
    esperada = datetime(2026, 12, 5, 18) + desfase
    assert [s["fecha_vencimiento"] for s in cuerpo["subtareas"]] == [
        esperada.isoformat(timespec="seconds"),
        None,
    ]
    assert _vencimientos_guardados(id_tarea) == [esperada, None]
    assert _leer(cliente, id_tarea)["subtareas"] == cuerpo["subtareas"]
