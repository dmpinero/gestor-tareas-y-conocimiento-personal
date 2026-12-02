"""Consumo mensual de las CPOs: cada persona de la CPO descuenta horas una vez por mes
(carga manual). El exceso se permite y marca la CPO como excedida. Incluye el
histórico de consumo de cada persona."""

import pytest
from fastapi.testclient import TestClient

from tests.integracion.ayudantes_cpos import (
    CPOS,
    PERSONAS,
    anadir_consumo,
    asociar,
    cliente_con_tablas_vacias,
    crear_cpo,
    crear_persona,
    crear_servicio,
)

_CPO_NO_ENCONTRADA = {"detalle": "CPO no encontrada"}
_CONSUMO_NO_ENCONTRADO = {"detalle": "Consumo no encontrado"}
_PERSONA_NO_ENCONTRADA = {"detalle": "Persona no encontrada"}
_NO_ASOCIADA = {"detalle": "La persona no está asociada a la CPO."}
_DUPLICADO = {"detalle": "Ya hay un consumo de esa persona en ese mes para esta CPO."}


@pytest.fixture
def cliente() -> TestClient:
    return cliente_con_tablas_vacias()


@pytest.fixture
def escenario(cliente: TestClient) -> dict:
    """Una CPO de 10 horas con dos personas; una tercera está en el servicio pero no en
    la CPO."""
    servicio = crear_servicio(cliente, "Acme", "Web")
    zoe = crear_persona(cliente, "Zoe")
    ana = crear_persona(cliente, "ana")
    fuera = crear_persona(cliente, "Fuera")
    asociar(cliente, servicio["id"], zoe["id"], ana["id"], fuera["id"])
    cpo = crear_cpo(cliente, "CPO-1", 10, servicio["id"], zoe["id"], ana["id"])
    return {"servicio": servicio, "cpo": cpo, "zoe": zoe, "ana": ana, "fuera": fuera}


def _ruta(escenario: dict) -> str:
    return f"{CPOS}/{escenario['cpo']['id']}/consumos"


def test_anadir_un_consumo_devuelve_la_cpo_detallada(cliente: TestClient, escenario: dict) -> None:
    respuesta = cliente.post(
        _ruta(escenario),
        json={"persona_id": escenario["ana"]["id"], "mes": "2026-11", "horas": 2.5},
    )

    assert respuesta.status_code == 201, respuesta.text
    cpo = respuesta.json()
    assert cpo["consumos"] == [
        {
            "id": cpo["consumos"][0]["id"],
            "persona": escenario["ana"],
            "mes": "2026-11",
            "horas": 2.5,
        }
    ]
    assert (cpo["horas_consumidas"], cpo["horas_restantes"], cpo["excedida"]) == (2.5, 7.5, False)
    assert cliente.get(f"{CPOS}/{escenario['cpo']['id']}").json() == cpo


def test_los_consumos_se_ordenan_por_mes_descendente_y_persona(
    cliente: TestClient, escenario: dict
) -> None:
    id_cpo, zoe, ana = escenario["cpo"]["id"], escenario["zoe"]["id"], escenario["ana"]["id"]
    anadir_consumo(cliente, id_cpo, zoe, "2026-10", 1)
    anadir_consumo(cliente, id_cpo, zoe, "2026-11", 1)
    anadir_consumo(cliente, id_cpo, ana, "2026-10", 1)
    cpo = anadir_consumo(cliente, id_cpo, ana, "2025-12", 1)

    assert [(c["mes"], c["persona"]["nombre"]) for c in cpo["consumos"]] == [
        ("2026-11", "Zoe"),
        ("2026-10", "ana"),
        ("2026-10", "Zoe"),
        ("2025-12", "ana"),
    ]


def test_el_exceso_se_permite_y_marca_la_cpo_como_excedida(
    cliente: TestClient, escenario: dict
) -> None:
    id_cpo, zoe, ana = escenario["cpo"]["id"], escenario["zoe"]["id"], escenario["ana"]["id"]
    justa = anadir_consumo(cliente, id_cpo, zoe, "2026-11", 6)
    justa = anadir_consumo(cliente, id_cpo, ana, "2026-11", 4)

    assert (justa["horas_consumidas"], justa["horas_restantes"], justa["excedida"]) == (
        10,
        0,
        False,
    )

    excedida = anadir_consumo(cliente, id_cpo, ana, "2026-12", 0.75)

    assert (excedida["horas_consumidas"], excedida["horas_restantes"]) == (10.75, -0.75)
    assert excedida["excedida"] is True
    resumen = next(c for c in cliente.get(CPOS).json() if c["id"] == id_cpo)
    assert (resumen["horas_consumidas"], resumen["horas_restantes"], resumen["excedida"]) == (
        10.75,
        -0.75,
        True,
    )


def test_un_consumo_por_persona_y_mes(cliente: TestClient, escenario: dict) -> None:
    id_cpo, ana, zoe = escenario["cpo"]["id"], escenario["ana"]["id"], escenario["zoe"]["id"]
    antes = anadir_consumo(cliente, id_cpo, ana, "2026-11", 1)

    respuesta = cliente.post(
        _ruta(escenario), json={"persona_id": ana, "mes": "2026-11", "horas": 2}
    )

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADO
    assert cliente.get(f"{CPOS}/{id_cpo}").json() == antes
    # Otra persona el mismo mes, u otro mes, sí.
    anadir_consumo(cliente, id_cpo, zoe, "2026-11", 1)
    anadir_consumo(cliente, id_cpo, ana, "2026-12", 1)


def test_la_misma_persona_y_mes_en_otra_cpo_si_se_puede(
    cliente: TestClient, escenario: dict
) -> None:
    ana = escenario["ana"]["id"]
    otra = crear_cpo(cliente, "CPO-2", 5, escenario["servicio"]["id"], ana)
    anadir_consumo(cliente, escenario["cpo"]["id"], ana, "2026-11", 1)

    assert len(anadir_consumo(cliente, otra["id"], ana, "2026-11", 1)["consumos"]) == 1


@pytest.mark.parametrize("persona", ["fuera", "inexistente"])
def test_una_persona_que_no_esta_en_la_cpo_responde_422(
    cliente: TestClient, escenario: dict, persona: str
) -> None:
    id_persona = 999999 if persona == "inexistente" else escenario[persona]["id"]

    respuesta = cliente.post(
        _ruta(escenario), json={"persona_id": id_persona, "mes": "2026-11", "horas": 1}
    )

    assert respuesta.status_code == 422
    assert respuesta.json() == _NO_ASOCIADA
    assert cliente.get(f"{CPOS}/{escenario['cpo']['id']}").json()["consumos"] == []


@pytest.mark.parametrize(
    "cambios",
    [
        {"mes": "2026-13"},
        {"mes": "2026-00"},
        {"mes": "2026-1"},
        {"mes": "26-11"},
        {"mes": "2026-11-01"},
        {"mes": "noviembre"},
        {"horas": 0},
        {"horas": -1},
        {"horas": 1.005},
        {"horas": 10000},
        {"horas": "1"},
        {"persona_id": "x"},
    ],
)
def test_un_consumo_invalido_responde_422(
    cliente: TestClient, escenario: dict, cambios: dict
) -> None:
    cuerpo = {"persona_id": escenario["ana"]["id"], "mes": "2026-11", "horas": 1, **cambios}

    respuesta = cliente.post(_ruta(escenario), json=cuerpo)

    assert respuesta.status_code == 422
    assert cliente.get(f"{CPOS}/{escenario['cpo']['id']}").json()["consumos"] == []


@pytest.mark.parametrize("campo", ["persona_id", "mes", "horas"])
def test_los_campos_del_consumo_son_obligatorios(
    cliente: TestClient, escenario: dict, campo: str
) -> None:
    cuerpo = {"persona_id": escenario["ana"]["id"], "mes": "2026-11", "horas": 1}
    del cuerpo[campo]

    assert cliente.post(_ruta(escenario), json=cuerpo).status_code == 422


def test_admite_el_maximo_de_horas_de_un_consumo(cliente: TestClient, escenario: dict) -> None:
    cpo = anadir_consumo(
        cliente, escenario["cpo"]["id"], escenario["ana"]["id"], "2026-11", 9999.99
    )

    assert cpo["consumos"][0]["horas"] == 9999.99
    assert cpo["excedida"] is True


def test_cambiar_las_horas_de_un_consumo(cliente: TestClient, escenario: dict) -> None:
    id_cpo = escenario["cpo"]["id"]
    cpo = anadir_consumo(cliente, id_cpo, escenario["ana"]["id"], "2026-11", 1)
    id_consumo = cpo["consumos"][0]["id"]

    respuesta = cliente.put(f"{_ruta(escenario)}/{id_consumo}", json={"horas": 3.25})

    assert respuesta.status_code == 200
    actualizada = respuesta.json()
    assert actualizada["consumos"][0] == {**cpo["consumos"][0], "horas": 3.25}
    assert actualizada["horas_consumidas"] == 3.25
    assert cliente.get(f"{CPOS}/{id_cpo}").json() == actualizada


@pytest.mark.parametrize("horas", [0, -2, 1.001, 10000, "2"])
def test_cambiar_las_horas_valida_el_valor(
    cliente: TestClient, escenario: dict, horas: object
) -> None:
    id_cpo = escenario["cpo"]["id"]
    cpo = anadir_consumo(cliente, id_cpo, escenario["ana"]["id"], "2026-11", 1)
    id_consumo = cpo["consumos"][0]["id"]

    respuesta = cliente.put(f"{_ruta(escenario)}/{id_consumo}", json={"horas": horas})

    assert respuesta.status_code == 422
    assert cliente.get(f"{CPOS}/{id_cpo}").json() == cpo


def test_borrar_un_consumo_devuelve_la_cpo_detallada(cliente: TestClient, escenario: dict) -> None:
    id_cpo = escenario["cpo"]["id"]
    anadir_consumo(cliente, id_cpo, escenario["zoe"]["id"], "2026-11", 2)
    cpo = anadir_consumo(cliente, id_cpo, escenario["ana"]["id"], "2026-11", 1)
    de_ana = next(c for c in cpo["consumos"] if c["persona"]["nombre"] == "ana")

    respuesta = cliente.delete(f"{_ruta(escenario)}/{de_ana['id']}")

    assert respuesta.status_code == 200
    restante = respuesta.json()
    assert [c["persona"]["nombre"] for c in restante["consumos"]] == ["Zoe"]
    assert restante["horas_consumidas"] == 2
    assert cliente.get(f"{CPOS}/{id_cpo}").json() == restante


def test_consumos_y_cpos_que_no_existen_responden_404(cliente: TestClient, escenario: dict) -> None:
    ana = escenario["ana"]["id"]
    otra = crear_cpo(cliente, "CPO-2", 5, escenario["servicio"]["id"], ana)
    ajeno = anadir_consumo(cliente, otra["id"], ana, "2026-11", 1)["consumos"][0]["id"]

    sin_cpo = f"{CPOS}/999999/consumos"
    assert cliente.post(sin_cpo, json={"persona_id": ana, "mes": "2026-11", "horas": 1}).json() == (
        _CPO_NO_ENCONTRADA
    )
    for respuesta in (
        cliente.put(f"{sin_cpo}/{ajeno}", json={"horas": 1}),
        cliente.delete(f"{sin_cpo}/{ajeno}"),
    ):
        assert (respuesta.status_code, respuesta.json()) == (404, _CPO_NO_ENCONTRADA)

    # Un consumo de otra CPO tampoco se encuentra en esta.
    for id_consumo in (ajeno, 999999):
        ruta = f"{_ruta(escenario)}/{id_consumo}"
        for respuesta in (cliente.put(ruta, json={"horas": 2}), cliente.delete(ruta)):
            assert (respuesta.status_code, respuesta.json()) == (404, _CONSUMO_NO_ENCONTRADO)
    assert cliente.get(f"{CPOS}/{otra['id']}").json()["consumos"][0]["horas"] == 1


def test_historico_de_consumo_de_una_persona(cliente: TestClient, escenario: dict) -> None:
    ana = escenario["ana"]
    servicio = escenario["servicio"]
    soporte = crear_servicio(cliente, "Beta", "Soporte")
    asociar(cliente, soporte["id"], ana["id"])
    otra = crear_cpo(cliente, "A-CPO", 5, soporte["id"], ana["id"])
    id_cpo = escenario["cpo"]["id"]
    anadir_consumo(cliente, id_cpo, ana["id"], "2026-10", 1.5)
    anadir_consumo(cliente, id_cpo, ana["id"], "2026-11", 2)
    anadir_consumo(cliente, otra["id"], ana["id"], "2026-11", 3)
    anadir_consumo(cliente, id_cpo, escenario["zoe"]["id"], "2026-11", 4)

    respuesta = cliente.get(f"{PERSONAS}/{ana['id']}/consumos")

    assert respuesta.status_code == 200
    consumos = respuesta.json()
    # Las horas que le quedan a la CPO al final de cada mes cuentan a todas sus
    # personas (Zoe también consume de CPO-1 en noviembre).
    assert [{k: v for k, v in c.items() if k != "id"} for c in consumos] == [
        {
            "mes": "2026-11",
            "horas": 3,
            "pendiente": False,
            "servicio": soporte,
            "cpo": {
                "id": otra["id"],
                "codigo": "A-CPO",
                "horas": 5,
                "tarifa": None,
                "horas_restantes_fin_mes": 2,
                "servicio": soporte,
            },
        },
        {
            "mes": "2026-11",
            "horas": 2,
            "pendiente": False,
            "servicio": servicio,
            "cpo": {
                "id": id_cpo,
                "codigo": "CPO-1",
                "horas": 10,
                "tarifa": None,
                "horas_restantes_fin_mes": 2.5,
                "servicio": servicio,
            },
        },
        {
            "mes": "2026-10",
            "horas": 1.5,
            "pendiente": False,
            "servicio": servicio,
            "cpo": {
                "id": id_cpo,
                "codigo": "CPO-1",
                "horas": 10,
                "tarifa": None,
                "horas_restantes_fin_mes": 8.5,
                "servicio": servicio,
            },
        },
    ]
    assert all(isinstance(c["id"], int) for c in consumos)


def test_historico_vacio_y_persona_que_no_existe(cliente: TestClient, escenario: dict) -> None:
    assert cliente.get(f"{PERSONAS}/{escenario['fuera']['id']}/consumos").json() == []

    respuesta = cliente.get(f"{PERSONAS}/999999/consumos")

    assert respuesta.status_code == 404
    assert respuesta.json() == _PERSONA_NO_ENCONTRADA
