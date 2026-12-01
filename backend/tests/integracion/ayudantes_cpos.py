"""Ayudantes comunes de los tests de la API de personas, servicios, CPOs y consumos."""

from fastapi.testclient import TestClient

from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from gestor_tareas.main import crear_aplicacion
from tests.integracion.tablas import vaciar_tablas

PERSONAS = "/api/v1/personas"
SERVICIOS = "/api/v1/servicios"
CPOS = "/api/v1/cpos"


def cliente_con_tablas_vacias() -> TestClient:
    sesion = FabricaSesiones()
    try:
        vaciar_tablas(sesion)
    finally:
        sesion.close()
    return TestClient(crear_aplicacion())


def crear_persona(cliente: TestClient, nombre: str) -> dict:
    respuesta = cliente.post(PERSONAS, json={"nombre": nombre})
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def crear_servicio(cliente: TestClient, cliente_servicio: str, nombre: str) -> dict:
    respuesta = cliente.post(SERVICIOS, json={"cliente": cliente_servicio, "nombre": nombre})
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def asociar(cliente: TestClient, id_servicio: int, *ids_personas: int) -> list[dict]:
    respuesta = cliente.put(
        f"{SERVICIOS}/{id_servicio}/personas", json={"personas": list(ids_personas)}
    )
    assert respuesta.status_code == 200, respuesta.text
    return respuesta.json()


def crear_cpo(
    cliente: TestClient, codigo: str, horas: float, id_servicio: int, *ids_personas: int
) -> dict:
    respuesta = cliente.post(
        CPOS,
        json={
            "codigo": codigo,
            "horas": horas,
            "servicio_id": id_servicio,
            "personas": list(ids_personas),
        },
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def anadir_consumo(
    cliente: TestClient, id_cpo: int, id_persona: int, mes: str, horas: float
) -> dict:
    respuesta = cliente.post(
        f"{CPOS}/{id_cpo}/consumos", json={"persona_id": id_persona, "mes": mes, "horas": horas}
    )
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()
