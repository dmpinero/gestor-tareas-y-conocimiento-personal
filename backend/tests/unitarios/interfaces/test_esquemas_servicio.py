"""Cuerpo del alta y de la edición de un servicio: «cliente» y «nombre» son
obligatorios, se recortan los espacios de los extremos y tienen como mucho 200
caracteres."""

import pytest
from pydantic import ValidationError

from gestor_tareas.interfaces.api.v1.esquemas.servicio import ServicioEsquema
from gestor_tareas.main import crear_aplicacion


def test_recorta_los_espacios_de_los_extremos() -> None:
    datos = ServicioEsquema(cliente="  Acme ", nombre="\tSoporte web ")

    assert (datos.cliente, datos.nombre) == ("Acme", "Soporte web")


def test_admite_200_caracteres_tras_recortar() -> None:
    datos = ServicioEsquema(cliente=" " + "C" * 200 + " ", nombre="N" * 200)

    assert (len(datos.cliente), len(datos.nombre)) == (200, 200)


@pytest.mark.parametrize("campo", ["cliente", "nombre"])
@pytest.mark.parametrize("valor", ["", "   ", "　", "x" * 201])
def test_rechaza_un_campo_vacio_o_demasiado_largo(campo: str, valor: str) -> None:
    cuerpo = {"cliente": "Acme", "nombre": "Web", campo: valor}

    with pytest.raises(ValidationError):
        ServicioEsquema(**cuerpo)


@pytest.mark.parametrize("campo", ["cliente", "nombre"])
def test_los_dos_campos_son_obligatorios(campo: str) -> None:
    cuerpo = {"cliente": "Acme", "nombre": "Web"}
    del cuerpo[campo]

    with pytest.raises(ValidationError):
        ServicioEsquema(**cuerpo)


def test_el_contrato_publica_las_reglas_de_los_campos() -> None:
    esquemas = crear_aplicacion().openapi()["components"]["schemas"]
    propiedades = esquemas["ServicioEsquema"]["properties"]

    assert set(esquemas["ServicioEsquema"]["required"]) == {"cliente", "nombre"}
    for campo in ("cliente", "nombre"):
        assert propiedades[campo]["minLength"] == 1
        assert propiedades[campo]["maxLength"] == 200
        assert propiedades[campo]["pattern"] == r"\S"
    salida = esquemas["ServicioSalidaEsquema"]
    assert set(salida["properties"]) == {"id", "cliente", "nombre"}
