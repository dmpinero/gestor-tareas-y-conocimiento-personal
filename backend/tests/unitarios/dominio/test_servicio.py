"""Reglas de los servicios: el orden del listado (por cliente y después por nombre,
sin distinguir mayúsculas) y los mensajes de sus errores."""

from gestor_tareas.dominio.excepciones import EntidadNoEncontradaError, NombreDuplicadoError
from gestor_tareas.dominio.servicio.entidades import (
    LONGITUD_MAXIMA_CLIENTE,
    LONGITUD_MAXIMA_NOMBRE,
    Servicio,
    ordenar_servicios,
)
from gestor_tareas.dominio.servicio.errores import servicio_duplicado, servicio_no_encontrado


def test_cliente_y_nombre_tienen_como_mucho_200_caracteres() -> None:
    assert (LONGITUD_MAXIMA_CLIENTE, LONGITUD_MAXIMA_NOMBRE) == (200, 200)


def test_se_ordenan_por_cliente_y_despues_por_nombre_sin_distinguir_mayusculas() -> None:
    servicios = [
        Servicio(id=1, cliente="zeta", nombre="Soporte"),
        Servicio(id=2, cliente="Acme", nombre="soporte"),
        Servicio(id=3, cliente="acme", nombre="Auditoría"),
        Servicio(id=4, cliente="Beta", nombre="Web"),
    ]

    assert [s.id for s in ordenar_servicios(servicios)] == [3, 2, 4, 1]


def test_a_igual_cliente_y_nombre_desempata_la_grafia_y_despues_el_id() -> None:
    servicios = [
        Servicio(id=2, cliente="acme", nombre="web"),
        Servicio(id=1, cliente="Acme", nombre="Web"),
        Servicio(id=3, cliente="Acme", nombre="Web"),
    ]

    assert [s.id for s in ordenar_servicios(servicios)] == [1, 3, 2]


def test_mensajes_de_los_errores() -> None:
    no_encontrado = servicio_no_encontrado(7)
    duplicado = servicio_duplicado()

    assert isinstance(no_encontrado, EntidadNoEncontradaError)
    assert str(no_encontrado) == "Servicio no encontrado"
    assert isinstance(duplicado, NombreDuplicadoError)
    assert str(duplicado) == "Ya existe un servicio con ese cliente y nombre."


def test_los_acentos_no_cambian_el_orden_como_en_el_frontend() -> None:
    servicios = [
        Servicio(id=1, cliente="zeta corp", nombre="Web"),
        Servicio(id=2, cliente="Ábaco", nombre="Web"),
        Servicio(id=3, cliente="Acme", nombre="Web"),
    ]

    assert [s.id for s in ordenar_servicios(servicios)] == [2, 3, 1]
