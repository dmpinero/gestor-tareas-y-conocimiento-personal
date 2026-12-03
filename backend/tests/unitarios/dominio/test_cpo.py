"""Reglas de las CPOs: horas consumidas, restantes y exceso; el orden de las CPOs, de
sus consumos y del histórico de una persona; y los mensajes de sus errores."""

from datetime import date
from decimal import Decimal

from gestor_tareas.dominio.cpo.entidades import (
    HORAS_MAXIMAS_CONSUMO,
    HORAS_MAXIMAS_CPO,
    LONGITUD_MAXIMA_CODIGO,
    ConsumoCpo,
    ConsumoDePersona,
    Cpo,
    CpoDeConsumo,
    ordenar_consumos,
    ordenar_consumos_de_persona,
    ordenar_cpos,
)
from gestor_tareas.dominio.cpo.errores import (
    consumo_duplicado,
    consumo_no_encontrado,
    cpo_duplicada,
    cpo_no_encontrada,
    persona_con_consumos_en_la_cpo,
    persona_no_asociada_a_la_cpo,
    personas_no_asociadas_al_servicio,
)
from gestor_tareas.dominio.excepciones import (
    AsociacionInvalidaError,
    EntidadConDependenciasError,
    EntidadNoEncontradaError,
    NombreDuplicadoError,
)
from gestor_tareas.dominio.persona.entidades import Persona, ordenar_personas
from gestor_tareas.dominio.servicio.entidades import Servicio

_SERVICIO = Servicio(id=1, cliente="Acme", nombre="Web")
_ANA = Persona(id=1, nombre="ana")
_ZOE = Persona(id=2, nombre="Zoe")


def _cpo(horas: str, *consumos: str, codigo: str = "C", servicio: Servicio = _SERVICIO) -> Cpo:
    return Cpo(
        id=1,
        codigo=codigo,
        horas=Decimal(horas),
        servicio=servicio,
        personas=(_ANA,),
        consumos=tuple(
            ConsumoCpo(id=i, persona=_ANA, mes=date(2026, i, 1), horas=Decimal(h))
            for i, h in enumerate(consumos, start=1)
        ),
    )


def test_limites() -> None:
    limites = (LONGITUD_MAXIMA_CODIGO, HORAS_MAXIMAS_CPO, HORAS_MAXIMAS_CONSUMO)

    assert limites == (50, Decimal("99999.99"), Decimal("9999.99"))


def test_sin_consumos_quedan_todas_las_horas() -> None:
    cpo = _cpo("10")

    assert (cpo.horas_consumidas, cpo.horas_restantes, cpo.excedida) == (
        Decimal("0"),
        Decimal("10"),
        False,
    )


def test_consumir_justo_las_horas_no_la_excede() -> None:
    cpo = _cpo("10", "6.5", "3.5")

    assert (cpo.horas_consumidas, cpo.horas_restantes, cpo.excedida) == (
        Decimal("10.0"),
        Decimal("0"),
        False,
    )


def test_consumir_de_mas_la_excede_y_las_restantes_son_negativas() -> None:
    cpo = _cpo("10", "6.5", "3.51")

    assert cpo.horas_consumidas == Decimal("10.01")
    assert cpo.horas_restantes == Decimal("-0.01")
    assert cpo.excedida is True


def test_las_cpos_se_ordenan_por_servicio_y_codigo() -> None:
    beta = Servicio(id=2, cliente="beta", nombre="Web")
    auditoria = Servicio(id=3, cliente="ACME", nombre="Auditoría")
    cpos = [
        _cpo("1", codigo="B-1", servicio=beta),
        _cpo("1", codigo="z-2"),
        _cpo("1", codigo="a-1"),
        _cpo("1", codigo="Á-3", servicio=auditoria),
    ]

    assert [c.codigo for c in ordenar_cpos(cpos)] == ["Á-3", "a-1", "z-2", "B-1"]


def test_los_consumos_se_ordenan_por_mes_descendente_y_persona() -> None:
    consumos = [
        ConsumoCpo(id=1, persona=_ZOE, mes=date(2026, 10, 1), horas=Decimal(1)),
        ConsumoCpo(id=2, persona=_ZOE, mes=date(2026, 11, 1), horas=Decimal(1)),
        ConsumoCpo(id=3, persona=_ANA, mes=date(2026, 10, 1), horas=Decimal(1)),
        ConsumoCpo(id=4, persona=_ANA, mes=date(2025, 12, 1), horas=Decimal(1)),
    ]

    assert [c.id for c in ordenar_consumos(consumos)] == [2, 3, 1, 4]


def test_el_historico_de_una_persona_se_ordena_por_mes_descendente_y_codigo() -> None:
    def consumo(id_consumo: int, mes: date, codigo: str) -> ConsumoDePersona:
        cpo = CpoDeConsumo(
            id=id_consumo,
            codigo=codigo,
            horas=Decimal(10),
            tarifa=None,
            horas_restantes_fin_mes=Decimal(9),
            servicio=_SERVICIO,
        )
        return ConsumoDePersona(
            id=id_consumo, mes=mes, horas=Decimal(1), servicio=_SERVICIO, cpo=cpo
        )

    consumos = [
        consumo(1, date(2026, 10, 1), "A"),
        consumo(2, date(2026, 11, 1), "b"),
        consumo(3, date(2026, 11, 1), "Á"),
    ]

    assert [c.id for c in ordenar_consumos_de_persona(consumos)] == [3, 2, 1]


def test_las_personas_se_ordenan_sin_mayusculas_ni_acentos() -> None:
    personas = [Persona(3, "carlos"), Persona(1, "Ángel"), Persona(2, "Beatriz"), Persona(4, "ana")]

    assert [p.nombre for p in ordenar_personas(personas)] == ["ana", "Ángel", "Beatriz", "carlos"]


def test_mensajes_de_los_errores() -> None:
    casos = [
        (cpo_no_encontrada(1), EntidadNoEncontradaError, "CPO no encontrada"),
        (consumo_no_encontrado(1), EntidadNoEncontradaError, "Consumo no encontrado"),
        (cpo_duplicada(), NombreDuplicadoError, "Ya existe una CPO con ese código."),
        (
            consumo_duplicado(),
            NombreDuplicadoError,
            "Ya hay un consumo de esa persona en ese mes para esta CPO.",
        ),
        (
            personas_no_asociadas_al_servicio(),
            AsociacionInvalidaError,
            "Las personas de la CPO deben estar asociadas a su servicio.",
        ),
        (
            persona_no_asociada_a_la_cpo(),
            AsociacionInvalidaError,
            "La persona no está asociada a la CPO.",
        ),
        (
            persona_con_consumos_en_la_cpo(),
            EntidadConDependenciasError,
            "La persona tiene consumos en esta CPO.",
        ),
    ]

    for error, tipo, mensaje in casos:
        assert isinstance(error, tipo)
        assert str(error) == mensaje
