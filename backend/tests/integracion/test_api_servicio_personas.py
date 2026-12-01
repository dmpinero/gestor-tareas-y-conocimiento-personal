"""Personas de un servicio: se consultan ordenadas por nombre (sin mayúsculas ni
acentos) y se reemplaza el conjunto entero. No se puede quitar a una persona que está
en alguna CPO del servicio. Borrar un servicio con CPOs está prohibido; sin CPOs, se
borra con sus asociaciones."""

import pytest
from fastapi.testclient import TestClient

from tests.integracion.ayudantes_cpos import (
    CPOS,
    PERSONAS,
    SERVICIOS,
    asociar,
    cliente_con_tablas_vacias,
    crear_cpo,
    crear_persona,
    crear_servicio,
)

_SERVICIO_NO_ENCONTRADO = {"detalle": "Servicio no encontrado"}
_PERSONA_NO_ENCONTRADA = {"detalle": "Persona no encontrada"}
_PERSONA_CON_CPOS = {"detalle": "La persona tiene CPOs de este servicio."}
_SERVICIO_CON_CPOS = {"detalle": "El servicio tiene CPOs y no puede eliminarse."}


@pytest.fixture
def cliente() -> TestClient:
    return cliente_con_tablas_vacias()


def _nombres(cliente: TestClient, id_servicio: int) -> list[str]:
    respuesta = cliente.get(f"{SERVICIOS}/{id_servicio}/personas")
    assert respuesta.status_code == 200, respuesta.text
    return [p["nombre"] for p in respuesta.json()]


def test_un_servicio_nuevo_no_tiene_personas(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")

    assert cliente.get(f"{SERVICIOS}/{servicio['id']}/personas").json() == []


def test_asignar_reemplaza_el_conjunto_y_lo_devuelve_ordenado(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")
    zoe = crear_persona(cliente, "zoe")
    alvaro = crear_persona(cliente, "Álvaro")
    bea = crear_persona(cliente, "Bea")
    asociar(cliente, servicio["id"], zoe["id"])

    respuesta = cliente.put(
        f"{SERVICIOS}/{servicio['id']}/personas",
        json={"personas": [bea["id"], alvaro["id"], bea["id"]]},
    )

    assert respuesta.status_code == 200
    assert respuesta.json() == [alvaro, bea]
    assert _nombres(cliente, servicio["id"]) == ["Álvaro", "Bea"]


def test_ordena_sin_mayusculas_ni_acentos(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")
    ids = [crear_persona(cliente, n)["id"] for n in ("carlos", "Ángel", "Beatriz", "ana")]

    asociar(cliente, servicio["id"], *ids)

    assert _nombres(cliente, servicio["id"]) == ["ana", "Ángel", "Beatriz", "carlos"]


def test_una_lista_vacia_quita_todas_las_personas(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")
    ana = crear_persona(cliente, "Ana")
    asociar(cliente, servicio["id"], ana["id"])

    assert asociar(cliente, servicio["id"]) == []
    assert _nombres(cliente, servicio["id"]) == []
    assert [p["nombre"] for p in cliente.get(PERSONAS).json()] == ["Ana"]


def test_las_personas_de_cada_servicio_son_independientes(cliente: TestClient) -> None:
    web = crear_servicio(cliente, "Acme", "Web")
    soporte = crear_servicio(cliente, "Acme", "Soporte")
    ana = crear_persona(cliente, "Ana")
    bea = crear_persona(cliente, "Bea")

    asociar(cliente, web["id"], ana["id"])
    asociar(cliente, soporte["id"], ana["id"], bea["id"])

    assert _nombres(cliente, web["id"]) == ["Ana"]
    assert _nombres(cliente, soporte["id"]) == ["Ana", "Bea"]


def test_un_servicio_que_no_existe_responde_404(cliente: TestClient) -> None:
    ana = crear_persona(cliente, "Ana")
    ruta = f"{SERVICIOS}/999999/personas"

    for respuesta in (cliente.get(ruta), cliente.put(ruta, json={"personas": [ana["id"]]})):
        assert respuesta.status_code == 404
        assert respuesta.json() == _SERVICIO_NO_ENCONTRADO


def test_una_persona_que_no_existe_responde_404_sin_cambiar_nada(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")
    ana = crear_persona(cliente, "Ana")
    asociar(cliente, servicio["id"], ana["id"])

    respuesta = cliente.put(f"{SERVICIOS}/{servicio['id']}/personas", json={"personas": [999999]})

    assert respuesta.status_code == 404
    assert respuesta.json() == _PERSONA_NO_ENCONTRADA
    assert _nombres(cliente, servicio["id"]) == ["Ana"]


@pytest.mark.parametrize("cuerpo", [{}, {"personas": "1"}, {"personas": ["a"]}])
def test_un_cuerpo_invalido_responde_422(cliente: TestClient, cuerpo: dict) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")

    respuesta = cliente.put(f"{SERVICIOS}/{servicio['id']}/personas", json=cuerpo)

    assert respuesta.status_code == 422


def test_no_se_quita_una_persona_que_esta_en_una_cpo_del_servicio(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")
    ana = crear_persona(cliente, "Ana")
    bea = crear_persona(cliente, "Bea")
    asociar(cliente, servicio["id"], ana["id"], bea["id"])
    crear_cpo(cliente, "CPO-1", 10, servicio["id"], ana["id"])

    respuesta = cliente.put(
        f"{SERVICIOS}/{servicio['id']}/personas", json={"personas": [bea["id"]]}
    )

    assert respuesta.status_code == 409
    assert respuesta.json() == _PERSONA_CON_CPOS
    assert _nombres(cliente, servicio["id"]) == ["Ana", "Bea"]
    # Quitar a quien no está en ninguna CPO sí se puede.
    assert asociar(cliente, servicio["id"], ana["id"]) == [ana]


def test_una_cpo_de_otro_servicio_no_impide_quitar_a_la_persona(cliente: TestClient) -> None:
    web = crear_servicio(cliente, "Acme", "Web")
    soporte = crear_servicio(cliente, "Acme", "Soporte")
    ana = crear_persona(cliente, "Ana")
    asociar(cliente, web["id"], ana["id"])
    asociar(cliente, soporte["id"], ana["id"])
    crear_cpo(cliente, "CPO-1", 10, soporte["id"], ana["id"])

    assert asociar(cliente, web["id"]) == []


def test_no_se_borra_un_servicio_con_cpos(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")
    ana = crear_persona(cliente, "Ana")
    asociar(cliente, servicio["id"], ana["id"])
    cpo = crear_cpo(cliente, "CPO-1", 10, servicio["id"], ana["id"])

    respuesta = cliente.delete(f"{SERVICIOS}/{servicio['id']}")

    assert respuesta.status_code == 409
    assert respuesta.json() == _SERVICIO_CON_CPOS
    assert cliente.get(f"{SERVICIOS}/{servicio['id']}").status_code == 200
    assert _nombres(cliente, servicio["id"]) == ["Ana"]
    assert cliente.get(f"{CPOS}/{cpo['id']}").status_code == 200


def test_un_servicio_sin_cpos_se_borra_con_sus_asociaciones(cliente: TestClient) -> None:
    servicio = crear_servicio(cliente, "Acme", "Web")
    ana = crear_persona(cliente, "Ana")
    asociar(cliente, servicio["id"], ana["id"])

    respuesta = cliente.delete(f"{SERVICIOS}/{servicio['id']}")

    assert respuesta.status_code == 204
    assert cliente.get(f"{SERVICIOS}/{servicio['id']}").status_code == 404
    # La persona sigue en el catálogo y ya no está en uso: se puede borrar.
    assert cliente.delete(f"{PERSONAS}/{ana['id']}").status_code == 204
