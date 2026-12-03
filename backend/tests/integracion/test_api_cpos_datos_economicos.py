"""Datos económicos de las CPOs (descripción, tarifa €/h, facturado € y observaciones):
alta, edición como reemplazo completo, validación, y el importe (horas × tarifa) y el
pendiente de facturar (importe - facturado) en el detalle y en los listados."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from tests.integracion.ayudantes_cpos import (
    CPOS,
    SERVICIOS,
    asociar,
    cliente_con_tablas_vacias,
    crear_persona,
    crear_servicio,
)


@pytest.fixture
def cliente() -> TestClient:
    return cliente_con_tablas_vacias()


@pytest.fixture
def escenario(cliente: TestClient) -> dict:
    servicio = crear_servicio(cliente, "Acme", "Web")
    bea = crear_persona(cliente, "Bea")
    asociar(cliente, servicio["id"], bea["id"])
    return {"servicio": servicio, "bea": bea}


def _cuerpo(escenario: dict, **cambios: object) -> dict:
    cuerpo: dict = {
        "codigo": "CPO-1",
        "horas": 100,
        "servicio_id": escenario["servicio"]["id"],
        "personas": [escenario["bea"]["id"]],
    }
    cuerpo.update(cambios)
    return cuerpo


def _edicion(**cambios: object) -> dict:
    cuerpo = {k: v for k, v in cambios.items() if k != "servicio_id"}
    return cuerpo


def _guardado(id_cpo: int) -> tuple:
    sesion = FabricaSesiones()
    try:
        return tuple(
            sesion.execute(
                text(
                    "SELECT descripcion, tarifa, facturado, observaciones FROM cpos WHERE id = :id"
                ),
                {"id": id_cpo},
            ).one()
        )
    finally:
        sesion.close()


def _economicos(cpo: dict) -> dict:
    claves = (
        "descripcion",
        "tarifa",
        "facturado",
        "observaciones",
        "importe",
        "pendiente_facturar",
    )
    return {k: cpo[k] for k in claves}


def test_alta_con_datos_economicos_calcula_importe_y_pendiente(
    cliente: TestClient, escenario: dict
) -> None:
    respuesta = cliente.post(
        CPOS,
        json=_cuerpo(
            escenario,
            descripcion="  Bolsa de soporte 2026 ",
            tarifa=45.5,
            facturado=1000.25,
            observaciones="\nPagada en parte\t",
        ),
    )

    assert respuesta.status_code == 201, respuesta.text
    creada = respuesta.json()
    assert _economicos(creada) == {
        "descripcion": "Bolsa de soporte 2026",
        "tarifa": 45.5,
        "facturado": 1000.25,
        "observaciones": "Pagada en parte",
        "importe": 4550.0,
        "pendiente_facturar": 3549.75,
    }
    assert cliente.get(f"{CPOS}/{creada['id']}").json() == creada
    assert _guardado(creada["id"]) == (
        "Bolsa de soporte 2026",
        Decimal("45.50"),
        Decimal("1000.25"),
        "Pagada en parte",
    )


def test_sin_datos_economicos_no_hay_tarifa_y_el_facturado_es_0(
    cliente: TestClient, escenario: dict
) -> None:
    creada = cliente.post(CPOS, json=_cuerpo(escenario)).json()

    assert _economicos(creada) == {
        "descripcion": None,
        "tarifa": None,
        "facturado": 0,
        "observaciones": None,
        "importe": None,
        "pendiente_facturar": None,
    }
    assert _guardado(creada["id"]) == (None, None, Decimal("0.00"), None)


def test_los_textos_vacios_se_guardan_como_null(cliente: TestClient, escenario: dict) -> None:
    creada = cliente.post(
        CPOS, json=_cuerpo(escenario, descripcion="   ", observaciones="", tarifa=None)
    ).json()

    assert (creada["descripcion"], creada["observaciones"], creada["tarifa"]) == (None, None, None)
    assert _guardado(creada["id"])[0::3] == (None, None)


def test_el_importe_se_redondea_a_2_decimales(cliente: TestClient, escenario: dict) -> None:
    creada = cliente.post(CPOS, json=_cuerpo(escenario, horas=10.01, tarifa=3.33)).json()

    assert (creada["importe"], creada["pendiente_facturar"]) == (33.33, 33.33)


def test_la_edicion_es_un_reemplazo_completo(cliente: TestClient, escenario: dict) -> None:
    creada = cliente.post(
        CPOS,
        json=_cuerpo(escenario, descripcion="D", tarifa=50, facturado=100, observaciones="O"),
    ).json()
    ruta = f"{CPOS}/{creada['id']}"

    cambiada = cliente.put(
        ruta, json=_edicion(**_cuerpo(escenario, horas=20, tarifa=60, facturado=1500))
    )

    assert cambiada.status_code == 200, cambiada.text
    assert _economicos(cambiada.json()) == {
        "descripcion": None,
        "tarifa": 60,
        "facturado": 1500,
        "observaciones": None,
        "importe": 1200,
        "pendiente_facturar": -300,
    }
    assert _guardado(creada["id"]) == (None, Decimal("60.00"), Decimal("1500.00"), None)

    sin_nada = cliente.put(ruta, json=_edicion(**_cuerpo(escenario))).json()

    assert _economicos(sin_nada) == {
        "descripcion": None,
        "tarifa": None,
        "facturado": 0,
        "observaciones": None,
        "importe": None,
        "pendiente_facturar": None,
    }
    assert _guardado(creada["id"]) == (None, None, Decimal("0.00"), None)


def test_los_listados_devuelven_los_datos_economicos(cliente: TestClient, escenario: dict) -> None:
    creada = cliente.post(
        CPOS, json=_cuerpo(escenario, descripcion="D", tarifa=10, facturado=5)
    ).json()
    resumen = {k: v for k, v in creada.items() if k != "consumos"}

    assert cliente.get(CPOS).json() == [resumen]
    assert cliente.get(f"{SERVICIOS}/{escenario['servicio']['id']}/cpos").json() == [resumen]
    assert (resumen["importe"], resumen["pendiente_facturar"]) == (1000, 995)


@pytest.mark.parametrize(
    "cambios",
    [
        {"tarifa": 0},
        {"tarifa": -1},
        {"tarifa": 1.005},
        {"tarifa": 10000},
        {"tarifa": "10"},
        {"facturado": -0.01},
        {"facturado": 1.001},
        {"facturado": 100000000},
        {"facturado": None},
        {"descripcion": "d" * 501},
        {"observaciones": "o" * 2001},
    ],
)
def test_datos_economicos_invalidos_dan_422_y_no_guardan_nada(
    cliente: TestClient, escenario: dict, cambios: dict
) -> None:
    alta = cliente.post(CPOS, json=_cuerpo(escenario, **cambios))

    assert alta.status_code == 422
    assert cliente.get(CPOS).json() == []

    creada = cliente.post(CPOS, json=_cuerpo(escenario, codigo="OK", tarifa=5)).json()
    edicion = cliente.put(
        f"{CPOS}/{creada['id']}", json=_edicion(**_cuerpo(escenario, codigo="OK", **cambios))
    )

    assert edicion.status_code == 422
    assert _guardado(creada["id"]) == (None, Decimal("5.00"), Decimal("0.00"), None)


def test_limites_validos_de_los_datos_economicos(cliente: TestClient, escenario: dict) -> None:
    creada = cliente.post(
        CPOS,
        json=_cuerpo(
            escenario,
            horas=1,
            tarifa=9999.99,
            facturado=99999999.99,
            descripcion="d" * 500,
            observaciones="o" * 2000,
        ),
    )

    assert creada.status_code == 201, creada.text
    datos = creada.json()
    assert (datos["tarifa"], datos["facturado"]) == (9999.99, 99999999.99)
    assert (len(datos["descripcion"]), len(datos["observaciones"])) == (500, 2000)
    assert datos["pendiente_facturar"] == -99990000.0
