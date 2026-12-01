"""Cuerpos de las personas, las CPOs y sus consumos: el nombre de la persona (1-100),
el código de la CPO (1-50), las horas (número > 0 con como mucho 2 decimales y un
máximo) y el mes (`YYYY-MM`)."""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from gestor_tareas.interfaces.api.v1.esquemas.catalogos import PersonaEsquema
from gestor_tareas.interfaces.api.v1.esquemas.cpo import (
    ConsumoActualizarEsquema,
    ConsumoCrearEsquema,
    CpoActualizarEsquema,
    CpoCrearEsquema,
    texto_de_mes,
)
from gestor_tareas.main import crear_aplicacion


def test_el_nombre_de_la_persona_se_recorta_y_tiene_de_1_a_100_caracteres() -> None:
    assert PersonaEsquema(nombre="  Ana Ruiz Gil ").nombre == "Ana Ruiz Gil"
    assert len(PersonaEsquema(nombre="N" * 100).nombre) == 100
    for valor in ("", "   ", "N" * 101):
        with pytest.raises(ValidationError):
            PersonaEsquema(nombre=valor)


def test_la_cpo_recorta_el_codigo_y_convierte_las_horas_a_decimal() -> None:
    datos = CpoCrearEsquema(codigo=" CPO-1 ", horas=12.5, servicio_id=1, personas=[2, 3])

    assert datos.codigo == "CPO-1"
    assert datos.horas == Decimal("12.5")
    assert isinstance(datos.horas, Decimal)
    assert datos.personas == [2, 3]


@pytest.mark.parametrize("horas", [0.01, 1, 99999.99, 0.1, 1.1])
def test_horas_validas_de_la_cpo(horas: float) -> None:
    datos = CpoActualizarEsquema(codigo="C", horas=horas, personas=[1])

    assert datos.horas == Decimal(str(horas))


@pytest.mark.parametrize("horas", [0, -0.01, 1.234, 100000, 99999.991, "10", True, None])
def test_horas_invalidas_de_la_cpo(horas: object) -> None:
    with pytest.raises(ValidationError):
        CpoActualizarEsquema(codigo="C", horas=horas, personas=[1])


@pytest.mark.parametrize("codigo", ["", "   ", "x" * 51])
def test_codigo_invalido(codigo: str) -> None:
    with pytest.raises(ValidationError):
        CpoActualizarEsquema(codigo=codigo, horas=1, personas=[1])


def test_la_cpo_necesita_al_menos_una_persona() -> None:
    with pytest.raises(ValidationError):
        CpoCrearEsquema(codigo="C", horas=1, servicio_id=1, personas=[])


def test_el_consumo_convierte_el_mes_al_primer_dia() -> None:
    datos = ConsumoCrearEsquema(persona_id=1, mes="2026-11", horas=9999.99)

    assert datos.mes == date(2026, 11, 1)
    assert datos.horas == Decimal("9999.99")


@pytest.mark.parametrize(
    "mes", ["2026-13", "2026-00", "2026-1", "26-11", "2026-11-01", "0000-01", " 2026-11", "x"]
)
def test_mes_invalido(mes: str) -> None:
    with pytest.raises(ValidationError):
        ConsumoCrearEsquema(persona_id=1, mes=mes, horas=1)


@pytest.mark.parametrize("horas", [0, -1, 1.005, 10000, 9999.991, "1"])
def test_horas_invalidas_del_consumo(horas: object) -> None:
    with pytest.raises(ValidationError):
        ConsumoActualizarEsquema(horas=horas)


def test_texto_de_mes() -> None:
    assert texto_de_mes(date(2026, 3, 1)) == "2026-03"


def test_el_contrato_publica_las_horas_como_numero() -> None:
    esquemas = crear_aplicacion().openapi()["components"]["schemas"]
    horas_cpo = esquemas["CpoCrearEsquema"]["properties"]["horas"]
    horas_consumo = esquemas["ConsumoCrearEsquema"]["properties"]["horas"]
    mes = esquemas["ConsumoCrearEsquema"]["properties"]["mes"]

    assert horas_cpo == {
        "type": "number",
        "exclusiveMinimum": 0,
        "maximum": 99999.99,
        "title": "Horas",
    }
    assert horas_consumo["maximum"] == 9999.99
    assert mes["type"] == "string"
    assert mes["pattern"].startswith("^")
    assert esquemas["CpoCrearEsquema"]["properties"]["personas"]["minItems"] == 1
    assert esquemas["CpoResumenEsquema"]["properties"]["horas"]["type"] == "number"
