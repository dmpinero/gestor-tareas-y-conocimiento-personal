"""Cuerpos nuevos de la Excel de control: los datos económicos de la CPO (descripción,
tarifa, facturado y observaciones) y las horas pendientes de CPO."""

from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from gestor_tareas.dominio.cpo.entidades import DatosEconomicosCpo
from gestor_tareas.interfaces.api.v1.esquemas.cpo import (
    AsignarConsumoPendienteEsquema,
    ConsumoPendienteActualizarEsquema,
    ConsumoPendienteCrearEsquema,
    CpoActualizarEsquema,
    CpoCrearEsquema,
)
from gestor_tareas.main import crear_aplicacion


def _cpo(**campos: object) -> CpoActualizarEsquema:
    return CpoActualizarEsquema(codigo="C", horas=1, personas=[1], **campos)


def test_sin_datos_economicos_quedan_los_valores_por_defecto() -> None:
    datos = _cpo()

    assert (datos.descripcion, datos.tarifa, datos.facturado, datos.observaciones) == (
        None,
        None,
        Decimal(0),
        None,
    )
    assert datos.economicos() == DatosEconomicosCpo()


def test_los_datos_economicos_se_recortan_y_convierten_a_decimal() -> None:
    datos = CpoCrearEsquema(
        codigo="C",
        horas=1,
        servicio_id=1,
        personas=[1],
        descripcion="  Bolsa 2026 ",
        tarifa=45.5,
        facturado=1000.25,
        observaciones="\tPagada en parte\n",
    )

    assert datos.economicos() == DatosEconomicosCpo(
        descripcion="Bolsa 2026",
        tarifa=Decimal("45.5"),
        facturado=Decimal("1000.25"),
        observaciones="Pagada en parte",
    )
    assert isinstance(datos.tarifa, Decimal)
    assert isinstance(datos.facturado, Decimal)


@pytest.mark.parametrize("valor", ["", "   ", None])
def test_los_textos_vacios_quedan_en_null(valor: object) -> None:
    datos = _cpo(descripcion=valor, observaciones=valor)

    assert (datos.descripcion, datos.observaciones) == (None, None)


def test_longitud_maxima_de_los_textos() -> None:
    assert len(_cpo(descripcion="d" * 500).descripcion) == 500
    assert len(_cpo(observaciones="o" * 2000).observaciones) == 2000
    # Se recorta antes de medir.
    assert len(_cpo(descripcion=" " + "d" * 500 + " ").descripcion) == 500
    with pytest.raises(ValidationError):
        _cpo(descripcion="d" * 501)
    with pytest.raises(ValidationError):
        _cpo(observaciones="o" * 2001)
    with pytest.raises(ValidationError):
        _cpo(descripcion=12)


@pytest.mark.parametrize("tarifa", [0.01, 1, 9999.99, 0.1, None])
def test_tarifas_validas(tarifa: object) -> None:
    esperada = None if tarifa is None else Decimal(str(tarifa))

    assert _cpo(tarifa=tarifa).tarifa == esperada


@pytest.mark.parametrize("tarifa", [0, -1, 1.005, 10000, 9999.991, "10", True])
def test_tarifas_invalidas(tarifa: object) -> None:
    with pytest.raises(ValidationError):
        _cpo(tarifa=tarifa)


@pytest.mark.parametrize("facturado", [0, 0.01, 99999999.99, 1234.5])
def test_facturado_valido(facturado: float) -> None:
    assert _cpo(facturado=facturado).facturado == Decimal(str(facturado))


@pytest.mark.parametrize("facturado", [-0.01, 1.001, 100000000, "1", True, None])
def test_facturado_invalido(facturado: object) -> None:
    with pytest.raises(ValidationError):
        _cpo(facturado=facturado)


def test_el_consumo_pendiente_usa_las_reglas_de_mes_y_horas_de_los_consumos() -> None:
    datos = ConsumoPendienteCrearEsquema(persona_id=1, mes="2026-11", horas=9999.99)

    assert (datos.persona_id, datos.mes, datos.horas) == (
        1,
        date(2026, 11, 1),
        Decimal("9999.99"),
    )
    assert ConsumoPendienteActualizarEsquema(horas=0.5).horas == Decimal("0.5")
    for invalido in ({"mes": "2026-13"}, {"horas": 0}, {"horas": 10000}, {"horas": 1.001}):
        with pytest.raises(ValidationError):
            ConsumoPendienteCrearEsquema(
                **{"persona_id": 1, "mes": "2026-11", "horas": 1, **invalido}
            )
    with pytest.raises(ValidationError):
        ConsumoPendienteActualizarEsquema(horas=-1)


def test_asignar_necesita_la_cpo() -> None:
    assert AsignarConsumoPendienteEsquema(cpo_id=3).cpo_id == 3
    with pytest.raises(ValidationError):
        AsignarConsumoPendienteEsquema()


def test_el_contrato_publica_los_datos_economicos_como_numeros_y_nulos() -> None:
    esquemas = crear_aplicacion().openapi()["components"]["schemas"]
    entrada = esquemas["CpoCrearEsquema"]["properties"]
    salida = esquemas["CpoResumenEsquema"]["properties"]

    assert entrada["tarifa"]["anyOf"] == [
        {"type": "number", "exclusiveMinimum": 0, "maximum": 9999.99},
        {"type": "null"},
    ]
    assert entrada["facturado"]["type"] == "number"
    assert entrada["facturado"]["minimum"] == 0
    assert entrada["facturado"]["maximum"] == 99999999.99
    assert {"type": "string", "maxLength": 500} in entrada["descripcion"]["anyOf"]
    assert {"type": "string", "maxLength": 2000} in entrada["observaciones"]["anyOf"]
    assert set(esquemas["CpoCrearEsquema"]["required"]) == {
        "codigo",
        "horas",
        "servicio_id",
        "personas",
    }
    for campo in ("descripcion", "tarifa", "facturado", "observaciones"):
        assert campo in salida
    for campo in ("importe", "pendiente_facturar"):
        assert {"type": "number"} in salida[campo]["anyOf"]
    persona = esquemas["CpoDePersonaEsquema"]["properties"]
    assert persona["horas_persona"]["type"] == "number"
