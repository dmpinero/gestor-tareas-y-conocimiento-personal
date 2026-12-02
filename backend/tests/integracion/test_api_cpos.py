"""API de las CPOs (bolsas de horas de un servicio con una o más personas): alta,
listados, consulta, edición y borrado, con sus reglas de validación."""

import pytest
from fastapi.testclient import TestClient

from tests.integracion.ayudantes_cpos import (
    CPOS,
    PERSONAS,
    SERVICIOS,
    anadir_consumo,
    asociar,
    cliente_con_tablas_vacias,
    crear_cpo,
    crear_persona,
    crear_servicio,
)

_CPO_NO_ENCONTRADA = {"detalle": "CPO no encontrada"}
_SERVICIO_NO_ENCONTRADO = {"detalle": "Servicio no encontrado"}
_PERSONA_NO_ENCONTRADA = {"detalle": "Persona no encontrada"}
_DUPLICADA = {"detalle": "Ya existe una CPO con ese código."}
_NO_ASOCIADAS = {"detalle": "Las personas de la CPO deben estar asociadas a su servicio."}
_CON_CONSUMOS = {"detalle": "La persona tiene consumos en esta CPO."}


@pytest.fixture
def cliente() -> TestClient:
    return cliente_con_tablas_vacias()


@pytest.fixture
def escenario(cliente: TestClient) -> dict:
    """Un servicio con dos personas asociadas (y una tercera persona sin asociar)."""
    servicio = crear_servicio(cliente, "Acme", "Web")
    bea = crear_persona(cliente, "Bea")
    alvaro = crear_persona(cliente, "Álvaro")
    otra = crear_persona(cliente, "Otra")
    asociar(cliente, servicio["id"], bea["id"], alvaro["id"])
    return {"servicio": servicio, "bea": bea, "alvaro": alvaro, "otra": otra}


def _cuerpo(escenario: dict, **cambios: object) -> dict:
    cuerpo: dict = {
        "codigo": "CPO-1",
        "horas": 100,
        "servicio_id": escenario["servicio"]["id"],
        "personas": [escenario["bea"]["id"]],
    }
    cuerpo.update(cambios)
    return cuerpo


def _codigos(cliente: TestClient) -> list[str]:
    respuesta = cliente.get(CPOS)
    assert respuesta.status_code == 200
    return [c["codigo"] for c in respuesta.json()]


def test_alta_devuelve_la_cpo_detallada(cliente: TestClient, escenario: dict) -> None:
    servicio = escenario["servicio"]
    respuesta = cliente.post(
        CPOS,
        json=_cuerpo(
            escenario,
            codigo="  CPO-2026 ",
            horas=120.5,
            personas=[escenario["bea"]["id"], escenario["alvaro"]["id"], escenario["bea"]["id"]],
        ),
    )

    assert respuesta.status_code == 201, respuesta.text
    creada = respuesta.json()
    assert creada == {
        "id": creada["id"],
        "codigo": "CPO-2026",
        "horas": 120.5,
        "servicio": servicio,
        "personas": [escenario["alvaro"], escenario["bea"]],
        "horas_consumidas": 0,
        "horas_restantes": 120.5,
        "excedida": False,
        "descripcion": None,
        "tarifa": None,
        "facturado": 0,
        "observaciones": None,
        "importe": None,
        "pendiente_facturar": None,
        "consumos": [],
    }
    assert cliente.get(f"{CPOS}/{creada['id']}").json() == creada


def test_el_listado_devuelve_el_resumen_sin_consumos(cliente: TestClient, escenario: dict) -> None:
    creada = crear_cpo(cliente, "CPO-1", 10, escenario["servicio"]["id"], escenario["bea"]["id"])

    listado = cliente.get(CPOS).json()

    resumen = {k: v for k, v in creada.items() if k != "consumos"}
    assert listado == [resumen]


def test_el_listado_ordena_por_servicio_y_codigo(cliente: TestClient, escenario: dict) -> None:
    ana = escenario["bea"]["id"]
    acme_web = escenario["servicio"]["id"]
    beta = crear_servicio(cliente, "beta", "Web")["id"]
    acme_auditoria = crear_servicio(cliente, "ACME", "Auditoría")["id"]
    asociar(cliente, beta, ana)
    asociar(cliente, acme_auditoria, ana)
    crear_cpo(cliente, "B-1", 1, beta, ana)
    crear_cpo(cliente, "z-2", 1, acme_web, ana)
    crear_cpo(cliente, "a-1", 1, acme_web, ana)
    crear_cpo(cliente, "Á-3", 1, acme_auditoria, ana)

    assert _codigos(cliente) == ["Á-3", "a-1", "z-2", "B-1"]
    respuesta = cliente.get(f"{SERVICIOS}/{acme_web}/cpos")
    assert respuesta.status_code == 200
    assert [c["codigo"] for c in respuesta.json()] == ["a-1", "z-2"]
    assert "consumos" not in respuesta.json()[0]


def test_las_cpos_de_un_servicio_que_no_existe_responden_404(cliente: TestClient) -> None:
    respuesta = cliente.get(f"{SERVICIOS}/999999/cpos")

    assert respuesta.status_code == 404
    assert respuesta.json() == _SERVICIO_NO_ENCONTRADO


def test_un_servicio_sin_cpos_devuelve_una_lista_vacia(
    cliente: TestClient, escenario: dict
) -> None:
    assert cliente.get(f"{SERVICIOS}/{escenario['servicio']['id']}/cpos").json() == []


@pytest.mark.parametrize("codigo", ["CPO-1", "cpo-1", " CPO-1 "])
def test_el_codigo_es_unico_sin_distinguir_mayusculas(
    cliente: TestClient, escenario: dict, codigo: str
) -> None:
    crear_cpo(cliente, "CPO-1", 10, escenario["servicio"]["id"], escenario["bea"]["id"])
    otro = crear_servicio(cliente, "Beta", "Web")
    asociar(cliente, otro["id"], escenario["bea"]["id"])

    respuesta = cliente.post(CPOS, json=_cuerpo(escenario, codigo=codigo, servicio_id=otro["id"]))

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADA
    assert _codigos(cliente) == ["CPO-1"]


def test_alta_con_un_servicio_que_no_existe_responde_404(
    cliente: TestClient, escenario: dict
) -> None:
    respuesta = cliente.post(CPOS, json=_cuerpo(escenario, servicio_id=999999))

    assert respuesta.status_code == 404
    assert respuesta.json() == _SERVICIO_NO_ENCONTRADO
    assert _codigos(cliente) == []


def test_alta_con_una_persona_que_no_existe_responde_404(
    cliente: TestClient, escenario: dict
) -> None:
    respuesta = cliente.post(CPOS, json=_cuerpo(escenario, personas=[999999]))

    assert respuesta.status_code == 404
    assert respuesta.json() == _PERSONA_NO_ENCONTRADA
    assert _codigos(cliente) == []


def test_alta_con_una_persona_no_asociada_al_servicio_responde_422(
    cliente: TestClient, escenario: dict
) -> None:
    respuesta = cliente.post(
        CPOS, json=_cuerpo(escenario, personas=[escenario["bea"]["id"], escenario["otra"]["id"]])
    )

    assert respuesta.status_code == 422
    assert respuesta.json() == _NO_ASOCIADAS
    assert _codigos(cliente) == []


@pytest.mark.parametrize(
    "cambios",
    [
        {"personas": []},
        {"codigo": ""},
        {"codigo": "   "},
        {"codigo": "x" * 51},
        {"horas": 0},
        {"horas": -1},
        {"horas": 1.234},
        {"horas": 100000},
        {"horas": 99999.991},
        {"horas": "10"},
        {"horas": True},
        {"personas": ["a"]},
    ],
)
def test_alta_y_edicion_invalidas_responden_422_sin_cambiar_nada(
    cliente: TestClient, escenario: dict, cambios: dict
) -> None:
    existente = crear_cpo(cliente, "CPO-1", 10, escenario["servicio"]["id"], escenario["bea"]["id"])

    cuerpo_alta = _cuerpo(escenario, codigo="CPO-2")
    cuerpo_alta.update(cambios)
    assert cliente.post(CPOS, json=cuerpo_alta).status_code == 422
    cuerpo_edicion = {"codigo": "CPO-1", "horas": 10, "personas": [escenario["bea"]["id"]]}
    cuerpo_edicion.update(cambios)
    assert cliente.put(f"{CPOS}/{existente['id']}", json=cuerpo_edicion).status_code == 422
    assert cliente.get(f"{CPOS}/{existente['id']}").json() == existente


@pytest.mark.parametrize("campo", ["codigo", "horas", "servicio_id", "personas"])
def test_los_campos_del_alta_son_obligatorios(
    cliente: TestClient, escenario: dict, campo: str
) -> None:
    cuerpo = _cuerpo(escenario)
    del cuerpo[campo]

    assert cliente.post(CPOS, json=cuerpo).status_code == 422


def test_admite_los_limites_del_codigo_y_de_las_horas(cliente: TestClient, escenario: dict) -> None:
    creada = crear_cpo(
        cliente, "C" * 50, 99999.99, escenario["servicio"]["id"], escenario["bea"]["id"]
    )
    minima = crear_cpo(cliente, "M", 0.01, escenario["servicio"]["id"], escenario["bea"]["id"])

    assert (len(creada["codigo"]), creada["horas"]) == (50, 99999.99)
    assert minima["horas"] == 0.01


def test_edicion_cambia_codigo_horas_y_personas_pero_no_el_servicio(
    cliente: TestClient, escenario: dict
) -> None:
    creada = crear_cpo(cliente, "CPO-1", 10, escenario["servicio"]["id"], escenario["bea"]["id"])
    otro = crear_servicio(cliente, "Beta", "Web")

    respuesta = cliente.put(
        f"{CPOS}/{creada['id']}",
        json={
            "codigo": " cpo-1b ",
            "horas": 20.25,
            "personas": [escenario["alvaro"]["id"]],
            "servicio_id": otro["id"],
        },
    )

    assert respuesta.status_code == 200, respuesta.text
    esperada = {
        **creada,
        "codigo": "cpo-1b",
        "horas": 20.25,
        "personas": [escenario["alvaro"]],
        "horas_restantes": 20.25,
    }
    assert respuesta.json() == esperada
    assert cliente.get(f"{CPOS}/{creada['id']}").json() == esperada


def test_edicion_puede_cambiar_solo_las_mayusculas_del_codigo(
    cliente: TestClient, escenario: dict
) -> None:
    creada = crear_cpo(cliente, "cpo-1", 10, escenario["servicio"]["id"], escenario["bea"]["id"])

    respuesta = cliente.put(
        f"{CPOS}/{creada['id']}",
        json={"codigo": "CPO-1", "horas": 10, "personas": [escenario["bea"]["id"]]},
    )

    assert respuesta.status_code == 200
    assert _codigos(cliente) == ["CPO-1"]


def test_edicion_hacia_un_codigo_que_ya_existe_responde_409(
    cliente: TestClient, escenario: dict
) -> None:
    crear_cpo(cliente, "CPO-1", 10, escenario["servicio"]["id"], escenario["bea"]["id"])
    otra = crear_cpo(cliente, "CPO-2", 10, escenario["servicio"]["id"], escenario["bea"]["id"])

    respuesta = cliente.put(
        f"{CPOS}/{otra['id']}",
        json={"codigo": "cpo-1", "horas": 10, "personas": [escenario["bea"]["id"]]},
    )

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADA
    assert _codigos(cliente) == ["CPO-1", "CPO-2"]


def test_edicion_con_personas_no_asociadas_o_inexistentes(
    cliente: TestClient, escenario: dict
) -> None:
    creada = crear_cpo(cliente, "CPO-1", 10, escenario["servicio"]["id"], escenario["bea"]["id"])
    ruta = f"{CPOS}/{creada['id']}"

    no_asociada = cliente.put(
        ruta, json={"codigo": "CPO-1", "horas": 10, "personas": [escenario["otra"]["id"]]}
    )
    inexistente = cliente.put(ruta, json={"codigo": "CPO-1", "horas": 10, "personas": [999999]})

    assert (no_asociada.status_code, no_asociada.json()) == (422, _NO_ASOCIADAS)
    assert (inexistente.status_code, inexistente.json()) == (404, _PERSONA_NO_ENCONTRADA)
    assert cliente.get(ruta).json() == creada


def test_edicion_no_quita_a_una_persona_con_consumos(cliente: TestClient, escenario: dict) -> None:
    bea, alvaro = escenario["bea"]["id"], escenario["alvaro"]["id"]
    creada = crear_cpo(cliente, "CPO-1", 10, escenario["servicio"]["id"], bea, alvaro)
    con_consumo = anadir_consumo(cliente, creada["id"], bea, "2026-11", 3)
    ruta = f"{CPOS}/{creada['id']}"

    respuesta = cliente.put(ruta, json={"codigo": "CPO-1", "horas": 10, "personas": [alvaro]})

    assert respuesta.status_code == 409
    assert respuesta.json() == _CON_CONSUMOS
    assert cliente.get(ruta).json() == con_consumo
    # Quitar a quien no tiene consumos sí se puede.
    sin_alvaro = cliente.put(ruta, json={"codigo": "CPO-1", "horas": 10, "personas": [bea]})
    assert sin_alvaro.status_code == 200
    assert sin_alvaro.json()["personas"] == [escenario["bea"]]


def test_borrado_quita_la_cpo_y_sus_consumos(cliente: TestClient, escenario: dict) -> None:
    bea = escenario["bea"]["id"]
    creada = crear_cpo(cliente, "CPO-1", 10, escenario["servicio"]["id"], bea)
    otra = crear_cpo(cliente, "CPO-2", 10, escenario["servicio"]["id"], bea)
    anadir_consumo(cliente, creada["id"], bea, "2026-11", 3)
    anadir_consumo(cliente, otra["id"], bea, "2026-11", 1)

    respuesta = cliente.delete(f"{CPOS}/{creada['id']}")

    assert respuesta.status_code == 204
    assert respuesta.content == b""
    assert _codigos(cliente) == ["CPO-2"]
    assert cliente.get(f"{CPOS}/{creada['id']}").status_code == 404
    consumos = cliente.get(f"{PERSONAS}/{bea}/consumos").json()
    assert [c["cpo"]["codigo"] for c in consumos] == ["CPO-2"]


def test_una_cpo_que_no_existe_responde_404(cliente: TestClient, escenario: dict) -> None:
    ruta = f"{CPOS}/999999"
    cuerpo = {"codigo": "X", "horas": 1, "personas": [escenario["bea"]["id"]]}

    for respuesta in (cliente.get(ruta), cliente.put(ruta, json=cuerpo), cliente.delete(ruta)):
        assert respuesta.status_code == 404
        assert respuesta.json() == _CPO_NO_ENCONTRADA
