"""Horas «Pdte CPO»: consumos de una persona de un servicio sin CPO, únicos por
servicio, persona y mes, que después se asignan a una CPO del servicio. Impiden quitar
la persona del servicio y borrar el servicio o la persona."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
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

_SERVICIO_NO_ENCONTRADO = {"detalle": "Servicio no encontrado"}
_PENDIENTE_NO_ENCONTRADO = {"detalle": "Consumo pendiente no encontrado"}
_CPO_NO_ENCONTRADA = {"detalle": "CPO no encontrada"}
_NO_ASOCIADA_AL_SERVICIO = {"detalle": "La persona no está asociada al servicio."}
_NO_ASOCIADA_A_LA_CPO = {"detalle": "La persona no está asociada a la CPO."}
_PENDIENTE_DUPLICADO = {"detalle": "Ya hay horas pendientes de CPO de esa persona en ese mes."}
_CONSUMO_DUPLICADO = {"detalle": "Ya hay un consumo de esa persona en ese mes para esta CPO."}
_CON_PENDIENTES = {"detalle": "La persona tiene horas pendientes de CPO en este servicio."}
_SERVICIO_CON_PENDIENTES = {
    "detalle": "El servicio tiene horas pendientes de CPO y no puede eliminarse."
}
_SERVICIO_CON_CPOS = {"detalle": "El servicio tiene CPOs y no puede eliminarse."}
_PERSONA_EN_USO = {"detalle": "La persona está en uso y no puede eliminarse."}


@pytest.fixture
def cliente() -> TestClient:
    return cliente_con_tablas_vacias()


@pytest.fixture
def escenario(cliente: TestClient) -> dict:
    """Un servicio con tres personas (Zoe y ana en su CPO, Fuera solo en el servicio),
    otro servicio con su propia CPO y una persona sin servicio."""
    servicio = crear_servicio(cliente, "Acme", "Web")
    otro = crear_servicio(cliente, "Beta", "App")
    zoe = crear_persona(cliente, "Zoe")
    ana = crear_persona(cliente, "ana")
    fuera = crear_persona(cliente, "Fuera")
    suelta = crear_persona(cliente, "Suelta")
    asociar(cliente, servicio["id"], zoe["id"], ana["id"], fuera["id"])
    asociar(cliente, otro["id"], ana["id"])
    cpo = crear_cpo(cliente, "CPO-1", 10, servicio["id"], zoe["id"], ana["id"])
    cpo_otro = crear_cpo(cliente, "CPO-OTRO", 10, otro["id"], ana["id"])
    return {
        "servicio": servicio,
        "otro": otro,
        "zoe": zoe,
        "ana": ana,
        "fuera": fuera,
        "suelta": suelta,
        "cpo": cpo,
        "cpo_otro": cpo_otro,
    }


def _ruta(id_servicio: int) -> str:
    return f"{SERVICIOS}/{id_servicio}/consumos-pendientes"


def _crear(cliente: TestClient, id_servicio: int, id_persona: int, mes: str, horas: float) -> dict:
    respuesta = cliente.post(
        _ruta(id_servicio), json={"persona_id": id_persona, "mes": mes, "horas": horas}
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _filas_pendientes() -> list[tuple]:
    sesion = FabricaSesiones()
    try:
        return [
            tuple(f)
            for f in sesion.execute(
                text(
                    "SELECT servicio_id, persona_id, mes, horas FROM consumos_pendientes "
                    "ORDER BY id"
                )
            ).all()
        ]
    finally:
        sesion.close()


def test_alta_devuelve_el_pendiente_y_lo_guarda(cliente: TestClient, escenario: dict) -> None:
    servicio = escenario["servicio"]["id"]
    ana = escenario["ana"]

    respuesta = cliente.post(
        _ruta(servicio), json={"persona_id": ana["id"], "mes": "2026-11", "horas": 7.25}
    )

    assert respuesta.status_code == 201, respuesta.text
    creado = respuesta.json()
    assert creado == {"id": creado["id"], "persona": ana, "mes": "2026-11", "horas": 7.25}
    assert cliente.get(_ruta(servicio)).json() == [creado]
    (fila,) = _filas_pendientes()
    assert (fila[0], fila[1], str(fila[2]), str(fila[3])) == (
        servicio,
        ana["id"],
        "2026-11-01",
        "7.25",
    )


def test_el_listado_ordena_por_mes_descendente_y_nombre(
    cliente: TestClient, escenario: dict
) -> None:
    servicio = escenario["servicio"]["id"]
    zoe_oct = _crear(cliente, servicio, escenario["zoe"]["id"], "2026-10", 1)
    zoe_nov = _crear(cliente, servicio, escenario["zoe"]["id"], "2026-11", 1)
    ana_oct = _crear(cliente, servicio, escenario["ana"]["id"], "2026-10", 1)
    _crear(cliente, escenario["otro"]["id"], escenario["ana"]["id"], "2026-12", 1)

    listado = cliente.get(_ruta(servicio)).json()

    assert [p["id"] for p in listado] == [zoe_nov["id"], ana_oct["id"], zoe_oct["id"]]


def test_listar_alta_de_un_servicio_que_no_existe(cliente: TestClient, escenario: dict) -> None:
    listado = cliente.get(_ruta(999999))
    alta = cliente.post(
        _ruta(999999), json={"persona_id": escenario["ana"]["id"], "mes": "2026-11", "horas": 1}
    )

    assert (listado.status_code, listado.json()) == (404, _SERVICIO_NO_ENCONTRADO)
    assert (alta.status_code, alta.json()) == (404, _SERVICIO_NO_ENCONTRADO)


@pytest.mark.parametrize("quien", ["suelta", "inexistente"])
def test_la_persona_debe_estar_asociada_al_servicio(
    cliente: TestClient, escenario: dict, quien: str
) -> None:
    id_persona = escenario["suelta"]["id"] if quien == "suelta" else 999999

    respuesta = cliente.post(
        _ruta(escenario["servicio"]["id"]),
        json={"persona_id": id_persona, "mes": "2026-11", "horas": 1},
    )

    assert (respuesta.status_code, respuesta.json()) == (422, _NO_ASOCIADA_AL_SERVICIO)
    assert _filas_pendientes() == []


def test_un_pendiente_por_servicio_persona_y_mes(cliente: TestClient, escenario: dict) -> None:
    servicio = escenario["servicio"]["id"]
    ana = escenario["ana"]["id"]
    _crear(cliente, servicio, ana, "2026-11", 1)

    repetido = cliente.post(_ruta(servicio), json={"persona_id": ana, "mes": "2026-11", "horas": 2})

    assert (repetido.status_code, repetido.json()) == (409, _PENDIENTE_DUPLICADO)
    # Otro mes u otro servicio sí.
    _crear(cliente, servicio, ana, "2026-12", 1)
    _crear(cliente, escenario["otro"]["id"], ana, "2026-11", 1)
    assert len(_filas_pendientes()) == 3


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"mes": "2026-13", "horas": 1},
        {"mes": "26-11", "horas": 1},
        {"mes": "2026-11", "horas": 0},
        {"mes": "2026-11", "horas": 1.001},
        {"mes": "2026-11", "horas": 10000},
        {"mes": "2026-11", "horas": "1"},
    ],
)
def test_mes_y_horas_invalidos(cliente: TestClient, escenario: dict, cuerpo: dict) -> None:
    respuesta = cliente.post(
        _ruta(escenario["servicio"]["id"]), json={"persona_id": escenario["ana"]["id"], **cuerpo}
    )

    assert respuesta.status_code == 422
    assert _filas_pendientes() == []


def test_cambiar_las_horas(cliente: TestClient, escenario: dict) -> None:
    servicio = escenario["servicio"]["id"]
    creado = _crear(cliente, servicio, escenario["ana"]["id"], "2026-11", 1)

    respuesta = cliente.put(f"{_ruta(servicio)}/{creado['id']}", json={"horas": 9999.99})

    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json() == {**creado, "horas": 9999.99}
    assert str(_filas_pendientes()[0][3]) == "9999.99"
    invalida = cliente.put(f"{_ruta(servicio)}/{creado['id']}", json={"horas": 0})
    assert invalida.status_code == 422
    assert str(_filas_pendientes()[0][3]) == "9999.99"


def test_borrar_el_pendiente(cliente: TestClient, escenario: dict) -> None:
    servicio = escenario["servicio"]["id"]
    creado = _crear(cliente, servicio, escenario["ana"]["id"], "2026-11", 1)

    respuesta = cliente.delete(f"{_ruta(servicio)}/{creado['id']}")

    assert respuesta.status_code == 204
    assert _filas_pendientes() == []
    assert cliente.get(_ruta(servicio)).json() == []


def test_pendiente_que_no_existe_o_es_de_otro_servicio(
    cliente: TestClient, escenario: dict
) -> None:
    creado = _crear(cliente, escenario["servicio"]["id"], escenario["ana"]["id"], "2026-11", 1)
    otro = escenario["otro"]["id"]
    cpo_otro = escenario["cpo_otro"]["id"]

    for ruta in (f"{_ruta(otro)}/{creado['id']}", f"{_ruta(otro)}/999999"):
        cambio = cliente.put(ruta, json={"horas": 2})
        borrado = cliente.delete(ruta)
        asignacion = cliente.post(f"{ruta}/asignar", json={"cpo_id": cpo_otro})
        assert (cambio.status_code, cambio.json()) == (404, _PENDIENTE_NO_ENCONTRADO)
        assert (borrado.status_code, borrado.json()) == (404, _PENDIENTE_NO_ENCONTRADO)
        assert (asignacion.status_code, asignacion.json()) == (404, _PENDIENTE_NO_ENCONTRADO)
    # En un servicio que no existe tampoco está.
    asignacion = cliente.post(f"{_ruta(999999)}/{creado['id']}/asignar", json={"cpo_id": 1})
    assert (asignacion.status_code, asignacion.json()) == (404, _PENDIENTE_NO_ENCONTRADO)
    assert len(_filas_pendientes()) == 1
    assert cliente.get(f"{CPOS}/{cpo_otro}").json()["consumos"] == []


def test_asignar_crea_el_consumo_en_la_cpo_y_borra_el_pendiente(
    cliente: TestClient, escenario: dict
) -> None:
    servicio = escenario["servicio"]["id"]
    ana = escenario["ana"]
    creado = _crear(cliente, servicio, ana["id"], "2026-11", 3.5)
    id_cpo = escenario["cpo"]["id"]

    respuesta = cliente.post(f"{_ruta(servicio)}/{creado['id']}/asignar", json={"cpo_id": id_cpo})

    assert respuesta.status_code == 200, respuesta.text
    cpo = respuesta.json()
    assert cpo["id"] == id_cpo
    assert [{k: v for k, v in c.items() if k != "id"} for c in cpo["consumos"]] == [
        {"persona": ana, "mes": "2026-11", "horas": 3.5}
    ]
    assert (cpo["horas_consumidas"], cpo["horas_restantes"]) == (3.5, 6.5)
    assert cliente.get(f"{CPOS}/{id_cpo}").json() == cpo
    assert _filas_pendientes() == []
    assert cliente.get(_ruta(servicio)).json() == []


def test_asignar_a_una_cpo_que_no_existe_o_es_de_otro_servicio(
    cliente: TestClient, escenario: dict
) -> None:
    servicio = escenario["servicio"]["id"]
    creado = _crear(cliente, servicio, escenario["ana"]["id"], "2026-11", 1)
    ruta = f"{_ruta(servicio)}/{creado['id']}/asignar"

    for id_cpo in (999999, escenario["cpo_otro"]["id"]):
        respuesta = cliente.post(ruta, json={"cpo_id": id_cpo})
        assert (respuesta.status_code, respuesta.json()) == (404, _CPO_NO_ENCONTRADA)
    assert len(_filas_pendientes()) == 1
    assert cliente.get(f"{CPOS}/{escenario['cpo_otro']['id']}").json()["consumos"] == []


def test_asignar_a_una_cpo_sin_esa_persona_da_422_y_lo_conserva(
    cliente: TestClient, escenario: dict
) -> None:
    servicio = escenario["servicio"]["id"]
    creado = _crear(cliente, servicio, escenario["fuera"]["id"], "2026-11", 1)

    respuesta = cliente.post(
        f"{_ruta(servicio)}/{creado['id']}/asignar", json={"cpo_id": escenario["cpo"]["id"]}
    )

    assert (respuesta.status_code, respuesta.json()) == (422, _NO_ASOCIADA_A_LA_CPO)
    assert cliente.get(_ruta(servicio)).json() == [creado]
    assert cliente.get(f"{CPOS}/{escenario['cpo']['id']}").json()["consumos"] == []


def test_asignar_con_un_consumo_ya_en_ese_mes_da_409_y_lo_conserva(
    cliente: TestClient, escenario: dict
) -> None:
    servicio = escenario["servicio"]["id"]
    ana = escenario["ana"]["id"]
    id_cpo = escenario["cpo"]["id"]
    anadir_consumo(cliente, id_cpo, ana, "2026-11", 2)
    creado = _crear(cliente, servicio, ana, "2026-11", 5)

    respuesta = cliente.post(f"{_ruta(servicio)}/{creado['id']}/asignar", json={"cpo_id": id_cpo})

    assert (respuesta.status_code, respuesta.json()) == (409, _CONSUMO_DUPLICADO)
    assert cliente.get(_ruta(servicio)).json() == [creado]
    consumos = cliente.get(f"{CPOS}/{id_cpo}").json()["consumos"]
    assert [c["horas"] for c in consumos] == [2]


def test_no_se_quita_del_servicio_a_una_persona_con_pendientes(
    cliente: TestClient, escenario: dict
) -> None:
    servicio = escenario["servicio"]["id"]
    fuera = escenario["fuera"]["id"]
    _crear(cliente, servicio, fuera, "2026-11", 1)
    personas_cpo = [escenario["zoe"]["id"], escenario["ana"]["id"]]

    respuesta = cliente.put(f"{SERVICIOS}/{servicio}/personas", json={"personas": personas_cpo})

    assert (respuesta.status_code, respuesta.json()) == (409, _CON_PENDIENTES)
    ids = {p["id"] for p in cliente.get(f"{SERVICIOS}/{servicio}/personas").json()}
    assert fuera in ids
    # Sin sus horas pendientes, sí.
    pendiente = cliente.get(_ruta(servicio)).json()[0]
    cliente.delete(f"{_ruta(servicio)}/{pendiente['id']}")
    assert (
        cliente.put(f"{SERVICIOS}/{servicio}/personas", json={"personas": personas_cpo}).status_code
        == 200
    )


def test_los_pendientes_de_otro_servicio_no_impiden_quitar_a_la_persona(
    cliente: TestClient, escenario: dict
) -> None:
    servicio = escenario["servicio"]["id"]
    otro = escenario["otro"]["id"]
    asociar(cliente, otro, escenario["ana"]["id"], escenario["fuera"]["id"])
    _crear(cliente, servicio, escenario["fuera"]["id"], "2026-11", 1)

    respuesta = cliente.put(
        f"{SERVICIOS}/{otro}/personas", json={"personas": [escenario["ana"]["id"]]}
    )

    assert respuesta.status_code == 200, respuesta.text


def test_no_se_borra_un_servicio_con_pendientes(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Gamma", "Datos")["id"]
    persona = crear_persona(cliente, "Gema")["id"]
    asociar(cliente, servicio, persona)
    pendiente = _crear(cliente, servicio, persona, "2026-11", 1)

    respuesta = cliente.delete(f"{SERVICIOS}/{servicio}")

    assert (respuesta.status_code, respuesta.json()) == (409, _SERVICIO_CON_PENDIENTES)
    assert cliente.get(f"{SERVICIOS}/{servicio}").status_code == 200
    cliente.delete(f"{_ruta(servicio)}/{pendiente['id']}")
    assert cliente.delete(f"{SERVICIOS}/{servicio}").status_code == 204


def test_un_servicio_con_cpos_y_pendientes_da_el_mensaje_de_las_cpos(
    cliente: TestClient, escenario: dict
) -> None:
    servicio = escenario["servicio"]["id"]
    _crear(cliente, servicio, escenario["ana"]["id"], "2026-11", 1)

    respuesta = cliente.delete(f"{SERVICIOS}/{servicio}")

    assert (respuesta.status_code, respuesta.json()) == (409, _SERVICIO_CON_CPOS)


def test_no_se_borra_una_persona_con_pendientes(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Gamma", "Datos")["id"]
    persona = crear_persona(cliente, "Gema")["id"]
    asociar(cliente, servicio, persona)
    pendiente = _crear(cliente, servicio, persona, "2026-11", 1)
    # Con horas pendientes la persona no puede dejar el servicio, así que también está
    # asociada a él; la clave ajena de los pendientes lo impide de todos modos.
    respuesta = cliente.delete(f"{PERSONAS}/{persona}")

    assert (respuesta.status_code, respuesta.json()) == (409, _PERSONA_EN_USO)
    assert len(_filas_pendientes()) == 1
    cliente.delete(f"{_ruta(servicio)}/{pendiente['id']}")
    asociar(cliente, servicio)
    assert cliente.delete(f"{PERSONAS}/{persona}").status_code == 204
