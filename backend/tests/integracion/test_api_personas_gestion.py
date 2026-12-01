"""API de gestión del catálogo de personas: alta, cambio de nombre y borrado. El nombre
(nombre y dos apellidos en un solo campo) se recorta, tiene de 1 a 100 caracteres y es
único sin distinguir mayúsculas. No se puede borrar una persona en uso."""

import pytest
from fastapi.testclient import TestClient

from tests.integracion.ayudantes_cpos import (
    PERSONAS,
    anadir_consumo,
    asociar,
    cliente_con_tablas_vacias,
    crear_cpo,
    crear_persona,
    crear_servicio,
)

_DUPLICADA = {"detalle": "Ya existe una persona con ese nombre."}
_NO_ENCONTRADA = {"detalle": "Persona no encontrada"}
_EN_USO = {"detalle": "La persona está en uso y no puede eliminarse."}


@pytest.fixture
def cliente() -> TestClient:
    return cliente_con_tablas_vacias()


def _nombres(cliente: TestClient) -> list[str]:
    respuesta = cliente.get(PERSONAS)
    assert respuesta.status_code == 200
    return [p["nombre"] for p in respuesta.json()]


def test_alta_recorta_y_devuelve_la_persona(cliente: TestClient) -> None:
    creada = crear_persona(cliente, "  Ana García López ")

    assert set(creada) == {"id", "nombre"}
    assert creada["nombre"] == "Ana García López"
    assert cliente.get(PERSONAS).json() == [creada]


def test_el_listado_sigue_devolviendo_id_y_nombre(cliente: TestClient) -> None:
    crear_persona(cliente, "Bea")
    crear_persona(cliente, "ana")

    personas = cliente.get(PERSONAS).json()
    assert [set(p) for p in personas] == [{"id", "nombre"}, {"id", "nombre"}]
    assert _nombres(cliente) == ["ana", "Bea"]


@pytest.mark.parametrize("nombre", ["Ana Ruiz", "ANA RUIZ", " ana ruiz "])
def test_alta_repetida_sin_distinguir_mayusculas_responde_409(
    cliente: TestClient, nombre: str
) -> None:
    crear_persona(cliente, "Ana Ruiz")

    respuesta = cliente.post(PERSONAS, json={"nombre": nombre})

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADA
    assert _nombres(cliente) == ["Ana Ruiz"]


@pytest.mark.parametrize(
    "cuerpo", [{"nombre": ""}, {"nombre": "   "}, {"nombre": "x" * 101}, {}, {"nombre": 1}]
)
def test_alta_y_edicion_invalidas_responden_422_sin_cambiar_nada(
    cliente: TestClient, cuerpo: dict
) -> None:
    existente = crear_persona(cliente, "Ana")

    assert cliente.post(PERSONAS, json=cuerpo).status_code == 422
    assert cliente.put(f"{PERSONAS}/{existente['id']}", json=cuerpo).status_code == 422
    assert _nombres(cliente) == ["Ana"]


def test_admite_100_caracteres(cliente: TestClient) -> None:
    assert len(crear_persona(cliente, "N" * 100)["nombre"]) == 100


def test_edicion_cambia_el_nombre(cliente: TestClient) -> None:
    creada = crear_persona(cliente, "Ana")

    respuesta = cliente.put(f"{PERSONAS}/{creada['id']}", json={"nombre": " Ana Pérez Gil "})

    assert respuesta.status_code == 200
    assert respuesta.json() == {"id": creada["id"], "nombre": "Ana Pérez Gil"}
    assert _nombres(cliente) == ["Ana Pérez Gil"]


def test_edicion_puede_cambiar_solo_las_mayusculas(cliente: TestClient) -> None:
    creada = crear_persona(cliente, "ana")

    respuesta = cliente.put(f"{PERSONAS}/{creada['id']}", json={"nombre": "ANA"})

    assert respuesta.status_code == 200
    assert _nombres(cliente) == ["ANA"]


def test_edicion_hacia_un_nombre_que_ya_existe_responde_409(cliente: TestClient) -> None:
    crear_persona(cliente, "Ana")
    otra = crear_persona(cliente, "Bea")

    respuesta = cliente.put(f"{PERSONAS}/{otra['id']}", json={"nombre": "ANA"})

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADA
    assert _nombres(cliente) == ["Ana", "Bea"]


def test_borrado_quita_la_persona(cliente: TestClient) -> None:
    creada = crear_persona(cliente, "Ana")
    crear_persona(cliente, "Bea")

    respuesta = cliente.delete(f"{PERSONAS}/{creada['id']}")

    assert respuesta.status_code == 204
    assert respuesta.content == b""
    assert _nombres(cliente) == ["Bea"]


def test_una_persona_que_no_existe_responde_404(cliente: TestClient) -> None:
    crear_persona(cliente, "Ana")
    ruta = f"{PERSONAS}/999999"

    for respuesta in (cliente.put(ruta, json={"nombre": "Bea"}), cliente.delete(ruta)):
        assert respuesta.status_code == 404
        assert respuesta.json() == _NO_ENCONTRADA
    assert _nombres(cliente) == ["Ana"]


def test_no_se_borra_una_persona_asignada_a_una_tarea(cliente: TestClient) -> None:
    respuesta = cliente.post(
        "/api/v1/tareas",
        json={
            "nombre": "Tarea",
            "descripcion": "d",
            "fecha_creacion": "2026-11-26T09:00:00",
            "asignados": ["Ana"],
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    ana = cliente.get(PERSONAS).json()[0]

    respuesta = cliente.delete(f"{PERSONAS}/{ana['id']}")

    assert respuesta.status_code == 409
    assert respuesta.json() == _EN_USO
    assert _nombres(cliente) == ["Ana"]


def test_no_se_borra_una_persona_asociada_a_un_servicio(cliente: TestClient) -> None:
    ana = crear_persona(cliente, "Ana")
    servicio = crear_servicio(cliente, "Acme", "Web")
    asociar(cliente, servicio["id"], ana["id"])

    respuesta = cliente.delete(f"{PERSONAS}/{ana['id']}")

    assert respuesta.status_code == 409
    assert respuesta.json() == _EN_USO
    assert _nombres(cliente) == ["Ana"]


def test_no_se_borra_una_persona_de_una_cpo_ni_con_consumos(cliente: TestClient) -> None:
    ana = crear_persona(cliente, "Ana")
    servicio = crear_servicio(cliente, "Acme", "Web")
    asociar(cliente, servicio["id"], ana["id"])
    cpo = crear_cpo(cliente, "CPO-1", 10, servicio["id"], ana["id"])
    anadir_consumo(cliente, cpo["id"], ana["id"], "2026-11", 2)

    respuesta = cliente.delete(f"{PERSONAS}/{ana['id']}")

    assert respuesta.status_code == 409
    assert respuesta.json() == _EN_USO
    assert _nombres(cliente) == ["Ana"]
    assert len(cliente.get(f"/api/v1/cpos/{cpo['id']}").json()["consumos"]) == 1
