"""La persona como su pestaña de la Excel de control: sus CPOs (con importe, facturado,
pendiente y sus horas) y su histórico mes a mes, con las horas que le quedan a cada
CPO al final del mes y sus horas pendientes de CPO."""

import pytest
from fastapi.testclient import TestClient

from tests.integracion.ayudantes_cpos import (
    CPOS,
    PERSONAS,
    SERVICIOS,
    anadir_consumo,
    asociar,
    cliente_con_tablas_vacias,
    crear_persona,
    crear_servicio,
)

_PERSONA_NO_ENCONTRADA = {"detalle": "Persona no encontrada"}


@pytest.fixture
def cliente() -> TestClient:
    return cliente_con_tablas_vacias()


def _crear_cpo(
    cliente: TestClient,
    codigo: str,
    horas: float,
    servicio: int,
    *personas: int,
    **economicos: object,
) -> dict:
    respuesta = cliente.post(
        CPOS,
        json={
            "codigo": codigo,
            "horas": horas,
            "servicio_id": servicio,
            "personas": list(personas),
            **economicos,
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


@pytest.fixture
def escenario(cliente: TestClient) -> dict:
    """Ana está en tres CPOs de dos servicios (una con tarifa); Zoe comparte una con
    ella y tiene otra sola."""
    web = crear_servicio(cliente, "Acme", "Web")
    app = crear_servicio(cliente, "Beta", "App")
    ana = crear_persona(cliente, "Ana")
    zoe = crear_persona(cliente, "Zoe")
    asociar(cliente, web["id"], ana["id"], zoe["id"])
    asociar(cliente, app["id"], ana["id"])
    b = _crear_cpo(
        cliente,
        "b-2",
        10,
        web["id"],
        ana["id"],
        zoe["id"],
        tarifa=50,
        facturado=100,
        descripcion="Bolsa B",
    )
    a = _crear_cpo(cliente, "A-1", 20, web["id"], ana["id"])
    z = _crear_cpo(cliente, "Z-9", 5, app["id"], ana["id"])
    solo_zoe = _crear_cpo(cliente, "ZOE", 5, web["id"], zoe["id"])
    return {
        "web": web,
        "app": app,
        "ana": ana,
        "zoe": zoe,
        "a": a,
        "b": b,
        "z": z,
        "solo_zoe": solo_zoe,
    }


def _pendiente(cliente: TestClient, servicio: int, persona: int, mes: str, horas: float) -> dict:
    respuesta = cliente.post(
        f"{SERVICIOS}/{servicio}/consumos-pendientes",
        json={"persona_id": persona, "mes": mes, "horas": horas},
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def test_las_cpos_de_una_persona_con_sus_horas(cliente: TestClient, escenario: dict) -> None:
    ana = escenario["ana"]["id"]
    zoe = escenario["zoe"]["id"]
    anadir_consumo(cliente, escenario["b"]["id"], ana, "2026-10", 3)
    anadir_consumo(cliente, escenario["b"]["id"], zoe, "2026-10", 4)
    anadir_consumo(cliente, escenario["b"]["id"], ana, "2026-11", 1.5)

    respuesta = cliente.get(f"{PERSONAS}/{ana}/cpos")

    assert respuesta.status_code == 200
    cpos = respuesta.json()
    # Por servicio (cliente y nombre) y código, sin mayúsculas.
    assert [c["codigo"] for c in cpos] == ["A-1", "b-2", "Z-9"]
    resumen_b = {
        k: v
        for k, v in cliente.get(f"{CPOS}/{escenario['b']['id']}").json().items()
        if k != "consumos"
    }
    assert cpos[1] == {**resumen_b, "horas_persona": 4.5}
    assert (cpos[1]["importe"], cpos[1]["facturado"], cpos[1]["pendiente_facturar"]) == (
        500,
        100,
        400,
    )
    assert cpos[1]["horas_consumidas"] == 8.5
    assert cpos[0]["horas_persona"] == 0
    assert cpos[0]["importe"] is None
    assert [c["codigo"] for c in cliente.get(f"{PERSONAS}/{zoe}/cpos").json()] == ["b-2", "ZOE"]


def test_cpos_de_una_persona_sin_cpos_o_que_no_existe(cliente: TestClient) -> None:
    sola = crear_persona(cliente, "Sola")["id"]

    assert cliente.get(f"{PERSONAS}/{sola}/cpos").json() == []
    respuesta = cliente.get(f"{PERSONAS}/999999/cpos")
    assert (respuesta.status_code, respuesta.json()) == (404, _PERSONA_NO_ENCONTRADA)


def test_el_historico_incluye_los_pendientes_al_final_de_cada_mes(
    cliente: TestClient, escenario: dict
) -> None:
    ana = escenario["ana"]["id"]
    zoe = escenario["zoe"]["id"]
    web = escenario["web"]
    app = escenario["app"]
    b = escenario["b"]
    anadir_consumo(cliente, b["id"], ana, "2026-10", 3)
    anadir_consumo(cliente, b["id"], zoe, "2026-10", 4)
    anadir_consumo(cliente, b["id"], zoe, "2026-11", 2)
    anadir_consumo(cliente, b["id"], ana, "2026-12", 1.5)
    anadir_consumo(cliente, escenario["a"]["id"], ana, "2026-11", 6)
    pendiente_app = _pendiente(cliente, app["id"], ana, "2026-11", 2.5)
    pendiente_web = _pendiente(cliente, web["id"], ana, "2026-11", 1)
    _pendiente(cliente, web["id"], zoe, "2026-11", 9)

    respuesta = cliente.get(f"{PERSONAS}/{ana}/consumos")

    assert respuesta.status_code == 200
    consumos = respuesta.json()
    cpo_b = {"id": b["id"], "codigo": "b-2", "horas": 10, "tarifa": 50, "servicio": web}
    assert [{k: v for k, v in c.items() if k != "id"} for c in consumos] == [
        {
            "mes": "2026-12",
            "horas": 1.5,
            "pendiente": False,
            "servicio": web,
            # 10 - (3 + 4 + 2 + 1.5): cuenta lo de Zoe.
            "cpo": {**cpo_b, "horas_restantes_fin_mes": -0.5},
        },
        {
            "mes": "2026-11",
            "horas": 6,
            "pendiente": False,
            "servicio": web,
            "cpo": {
                "id": escenario["a"]["id"],
                "codigo": "A-1",
                "horas": 20,
                "tarifa": None,
                "horas_restantes_fin_mes": 14,
                "servicio": web,
            },
        },
        {"mes": "2026-11", "horas": 1, "pendiente": True, "servicio": web, "cpo": None},
        {"mes": "2026-11", "horas": 2.5, "pendiente": True, "servicio": app, "cpo": None},
        {
            "mes": "2026-10",
            "horas": 3,
            "pendiente": False,
            "servicio": web,
            "cpo": {**cpo_b, "horas_restantes_fin_mes": 3},
        },
    ]
    assert consumos[2]["id"] == pendiente_web["id"]
    assert consumos[3]["id"] == pendiente_app["id"]


def test_al_asignar_el_pendiente_pasa_a_ser_consumo_de_la_cpo(
    cliente: TestClient, escenario: dict
) -> None:
    ana = escenario["ana"]["id"]
    web = escenario["web"]["id"]
    pendiente = _pendiente(cliente, web, ana, "2026-11", 2)

    asignada = cliente.post(
        f"{SERVICIOS}/{web}/consumos-pendientes/{pendiente['id']}/asignar",
        json={"cpo_id": escenario["b"]["id"]},
    )
    assert asignada.status_code == 200, asignada.text

    (consumo,) = cliente.get(f"{PERSONAS}/{ana}/consumos").json()
    assert consumo["pendiente"] is False
    assert consumo["cpo"]["codigo"] == "b-2"
    assert consumo["cpo"]["horas_restantes_fin_mes"] == 8
    assert consumo["id"] == asignada.json()["consumos"][0]["id"]
    horas = {c["codigo"]: c["horas_persona"] for c in cliente.get(f"{PERSONAS}/{ana}/cpos").json()}
    assert horas == {"A-1": 0, "b-2": 2, "Z-9": 0}
