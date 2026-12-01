"""API de los servicios: alta, listado, consulta, edición y borrado. Cliente y nombre
se recortan, tienen de 1 a 200 caracteres y el par es único sin distinguir
mayúsculas. El listado se ordena por cliente y después por nombre."""

import pytest
from fastapi.testclient import TestClient

from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from gestor_tareas.main import crear_aplicacion
from tests.integracion.tablas import vaciar_tablas

_SERVICIOS = "/api/v1/servicios"
_DUPLICADO = {"detalle": "Ya existe un servicio con ese cliente y nombre."}
_NO_ENCONTRADO = {"detalle": "Servicio no encontrado"}


@pytest.fixture
def cliente() -> TestClient:
    sesion = FabricaSesiones()
    try:
        vaciar_tablas(sesion)
    finally:
        sesion.close()
    return TestClient(crear_aplicacion())


def _crear(cliente: TestClient, cliente_servicio: str, nombre: str) -> dict:
    respuesta = cliente.post(_SERVICIOS, json={"cliente": cliente_servicio, "nombre": nombre})
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _listado(cliente: TestClient) -> list[tuple[str, str]]:
    respuesta = cliente.get(_SERVICIOS)
    assert respuesta.status_code == 200
    return [(s["cliente"], s["nombre"]) for s in respuesta.json()]


def test_empieza_vacio(cliente: TestClient) -> None:
    assert cliente.get(_SERVICIOS).json() == []


def test_alta_recorta_y_devuelve_el_servicio(cliente: TestClient) -> None:
    creado = _crear(cliente, "  Acme ", "\tSoporte web ")

    assert set(creado) == {"id", "cliente", "nombre"}
    assert (creado["cliente"], creado["nombre"]) == ("Acme", "Soporte web")
    assert cliente.get(f"{_SERVICIOS}/{creado['id']}").json() == creado
    assert cliente.get(_SERVICIOS).json() == [creado]


def test_lista_por_cliente_y_despues_por_nombre_sin_distinguir_mayusculas(
    cliente: TestClient,
) -> None:
    _crear(cliente, "zeta", "Soporte")
    _crear(cliente, "Acme", "web")
    _crear(cliente, "acme", "Auditoría")
    _crear(cliente, "Beta", "Web")

    assert _listado(cliente) == [
        ("acme", "Auditoría"),
        ("Acme", "web"),
        ("Beta", "Web"),
        ("zeta", "Soporte"),
    ]


@pytest.mark.parametrize(
    ("cliente_servicio", "nombre"), [("Acme", "Web"), ("ACME", "web"), (" acme ", " WEB ")]
)
def test_alta_repetida_sin_distinguir_mayusculas_responde_409(
    cliente: TestClient, cliente_servicio: str, nombre: str
) -> None:
    _crear(cliente, "Acme", "Web")

    respuesta = cliente.post(_SERVICIOS, json={"cliente": cliente_servicio, "nombre": nombre})

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADO
    assert _listado(cliente) == [("Acme", "Web")]


def test_se_puede_repetir_el_cliente_o_el_nombre_por_separado(cliente: TestClient) -> None:
    _crear(cliente, "Acme", "Web")
    _crear(cliente, "Acme", "Soporte")
    _crear(cliente, "Beta", "Web")

    assert len(_listado(cliente)) == 3


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"cliente": "", "nombre": "Web"},
        {"cliente": "Acme", "nombre": "   "},
        {"cliente": "x" * 201, "nombre": "Web"},
        {"cliente": "Acme", "nombre": "x" * 201},
        {"cliente": "Acme"},
        {"nombre": "Web"},
        {"cliente": 1, "nombre": "Web"},
    ],
)
def test_alta_y_edicion_invalidas_responden_422_sin_cambiar_nada(
    cliente: TestClient, cuerpo: dict
) -> None:
    existente = _crear(cliente, "Acme", "Web")

    assert cliente.post(_SERVICIOS, json=cuerpo).status_code == 422
    assert cliente.put(f"{_SERVICIOS}/{existente['id']}", json=cuerpo).status_code == 422
    assert _listado(cliente) == [("Acme", "Web")]


def test_admite_200_caracteres(cliente: TestClient) -> None:
    creado = _crear(cliente, "C" * 200, "N" * 200)

    assert (len(creado["cliente"]), len(creado["nombre"])) == (200, 200)


def test_edicion_cambia_cliente_y_nombre(cliente: TestClient) -> None:
    creado = _crear(cliente, "Acme", "Web")

    respuesta = cliente.put(
        f"{_SERVICIOS}/{creado['id']}", json={"cliente": " Beta ", "nombre": "Soporte "}
    )

    assert respuesta.status_code == 200
    esperado = {"id": creado["id"], "cliente": "Beta", "nombre": "Soporte"}
    assert respuesta.json() == esperado
    assert cliente.get(f"{_SERVICIOS}/{creado['id']}").json() == esperado


def test_edicion_puede_cambiar_solo_las_mayusculas_del_propio_servicio(
    cliente: TestClient,
) -> None:
    creado = _crear(cliente, "Acme", "Web")

    respuesta = cliente.put(
        f"{_SERVICIOS}/{creado['id']}", json={"cliente": "ACME", "nombre": "web"}
    )

    assert respuesta.status_code == 200
    assert _listado(cliente) == [("ACME", "web")]


def test_edicion_hacia_un_par_que_ya_existe_responde_409(cliente: TestClient) -> None:
    _crear(cliente, "Acme", "Web")
    otro = _crear(cliente, "Beta", "Soporte")

    respuesta = cliente.put(f"{_SERVICIOS}/{otro['id']}", json={"cliente": "acme", "nombre": "WEB"})

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADO
    assert _listado(cliente) == [("Acme", "Web"), ("Beta", "Soporte")]


def test_borrado_quita_el_servicio(cliente: TestClient) -> None:
    creado = _crear(cliente, "Acme", "Web")
    _crear(cliente, "Beta", "Web")

    respuesta = cliente.delete(f"{_SERVICIOS}/{creado['id']}")

    assert respuesta.status_code == 204
    assert respuesta.content == b""
    assert _listado(cliente) == [("Beta", "Web")]
    assert cliente.get(f"{_SERVICIOS}/{creado['id']}").status_code == 404


def test_un_servicio_que_no_existe_responde_404(cliente: TestClient) -> None:
    _crear(cliente, "Acme", "Web")
    ruta = f"{_SERVICIOS}/999999"
    cuerpo = {"cliente": "Beta", "nombre": "Web"}

    for respuesta in (cliente.get(ruta), cliente.put(ruta, json=cuerpo), cliente.delete(ruta)):
        assert respuesta.status_code == 404
        assert respuesta.json() == _NO_ENCONTRADO
    assert _listado(cliente) == [("Acme", "Web")]
