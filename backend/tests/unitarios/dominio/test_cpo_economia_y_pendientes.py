"""Reglas nuevas de las CPOs de la Excel de control: importe y pendiente de facturar,
horas de una persona en la CPO, horas que le quedan a la CPO al final de un mes, los
consumos pendientes de CPO (su orden y su sitio en el histórico de una persona) y los
mensajes de sus errores."""

from datetime import date
from decimal import Decimal

from gestor_tareas.dominio.cpo.entidades import (
    FACTURADO_MAXIMO,
    LONGITUD_MAXIMA_DESCRIPCION,
    LONGITUD_MAXIMA_OBSERVACIONES,
    TARIFA_MAXIMA,
    ConsumoCpo,
    ConsumoDePersona,
    ConsumoPendiente,
    Cpo,
    CpoDeConsumo,
    DatosEconomicosCpo,
    ordenar_consumos_de_persona,
    ordenar_consumos_pendientes,
)
from gestor_tareas.dominio.cpo.errores import (
    consumo_pendiente_duplicado,
    consumo_pendiente_no_encontrado,
    persona_no_asociada_al_servicio,
)
from gestor_tareas.dominio.excepciones import (
    AsociacionInvalidaError,
    EntidadConDependenciasError,
    EntidadNoEncontradaError,
    NombreDuplicadoError,
)
from gestor_tareas.dominio.persona.entidades import Persona
from gestor_tareas.dominio.servicio.entidades import Servicio
from gestor_tareas.dominio.servicio.errores import (
    persona_con_consumos_pendientes_en_el_servicio,
    servicio_con_consumos_pendientes,
)

_SERVICIO = Servicio(id=1, cliente="Acme", nombre="Web")
_OTRO_SERVICIO = Servicio(id=2, cliente="Beta", nombre="App")
_ANA = Persona(id=1, nombre="ana")
_ZOE = Persona(id=2, nombre="Zoe")


def _cpo(
    horas: str,
    *consumos: tuple[Persona, date, str],
    tarifa: str | None = None,
    facturado: str = "0",
) -> Cpo:
    return Cpo(
        id=1,
        codigo="C",
        horas=Decimal(horas),
        servicio=_SERVICIO,
        personas=(_ANA, _ZOE),
        consumos=tuple(
            ConsumoCpo(id=i, persona=p, mes=m, horas=Decimal(h))
            for i, (p, m, h) in enumerate(consumos, start=1)
        ),
        descripcion="Bolsa",
        tarifa=None if tarifa is None else Decimal(tarifa),
        facturado=Decimal(facturado),
        observaciones="Notas",
    )


def test_limites_de_los_datos_economicos() -> None:
    limites = (TARIFA_MAXIMA, FACTURADO_MAXIMO, LONGITUD_MAXIMA_DESCRIPCION)

    assert limites == (Decimal("9999.99"), Decimal("99999999.99"), 500)
    assert LONGITUD_MAXIMA_OBSERVACIONES == 2000


def test_los_datos_economicos_por_defecto() -> None:
    datos = DatosEconomicosCpo()

    assert (datos.descripcion, datos.tarifa, datos.facturado, datos.observaciones) == (
        None,
        None,
        Decimal(0),
        None,
    )


def test_una_cpo_sin_datos_economicos_no_tiene_tarifa_ni_importe() -> None:
    cpo = Cpo(id=1, codigo="C", horas=Decimal(10), servicio=_SERVICIO, personas=(), consumos=())

    assert (cpo.descripcion, cpo.tarifa, cpo.facturado, cpo.observaciones) == (
        None,
        None,
        Decimal(0),
        None,
    )
    assert cpo.importe is None
    assert cpo.pendiente_facturar is None


def test_el_importe_es_horas_por_tarifa_y_el_pendiente_importe_menos_facturado() -> None:
    cpo = _cpo("100", tarifa="45.5", facturado="1000.25")

    assert cpo.importe == Decimal("4550.00")
    assert cpo.pendiente_facturar == Decimal("3549.75")


def test_el_importe_se_redondea_a_2_decimales() -> None:
    # 10.01 × 3.33 = 33.3333 → 33.33; 0.05 × 0.15 = 0.0075 → 0.01 (mitad hacia arriba).
    assert _cpo("10.01", tarifa="3.33").importe == Decimal("33.33")
    assert _cpo("0.05", tarifa="0.15").importe == Decimal("0.01")


def test_el_pendiente_de_facturar_puede_ser_negativo() -> None:
    assert _cpo("1", tarifa="10", facturado="15").pendiente_facturar == Decimal("-5.00")


def test_sin_tarifa_no_hay_importe_ni_pendiente_aunque_haya_facturado() -> None:
    cpo = _cpo("10", facturado="5")

    assert (cpo.importe, cpo.pendiente_facturar) == (None, None)


def test_horas_de_una_persona_en_la_cpo() -> None:
    cpo = _cpo(
        "100",
        (_ANA, date(2026, 1, 1), "3.5"),
        (_ZOE, date(2026, 1, 1), "2"),
        (_ANA, date(2026, 2, 1), "1.25"),
    )

    assert cpo.horas_de_persona(_ANA.id) == Decimal("4.75")
    assert cpo.horas_de_persona(_ZOE.id) == Decimal("2")
    assert cpo.horas_de_persona(99) == Decimal(0)


def test_horas_restantes_al_final_de_un_mes_cuentan_todas_las_personas_hasta_ese_mes() -> None:
    cpo = _cpo(
        "10",
        (_ANA, date(2026, 1, 1), "3"),
        (_ZOE, date(2026, 1, 1), "2"),
        (_ANA, date(2026, 3, 1), "6"),
    )

    assert cpo.horas_restantes_al_final_de(date(2025, 12, 1)) == Decimal("10")
    assert cpo.horas_restantes_al_final_de(date(2026, 1, 1)) == Decimal("5")
    assert cpo.horas_restantes_al_final_de(date(2026, 2, 1)) == Decimal("5")
    assert cpo.horas_restantes_al_final_de(date(2026, 3, 1)) == Decimal("-1")


def _de_cpo(id_consumo: int, mes: date, codigo: str) -> ConsumoDePersona:
    cpo = CpoDeConsumo(
        id=id_consumo,
        codigo=codigo,
        horas=Decimal(10),
        tarifa=Decimal(50),
        horas_restantes_fin_mes=Decimal(9),
        servicio=_SERVICIO,
    )
    return ConsumoDePersona(id=id_consumo, mes=mes, horas=Decimal(1), servicio=_SERVICIO, cpo=cpo)


def _pendiente(id_consumo: int, mes: date, servicio: Servicio = _SERVICIO) -> ConsumoDePersona:
    return ConsumoDePersona(id=id_consumo, mes=mes, horas=Decimal(1), servicio=servicio, cpo=None)


def test_un_consumo_del_historico_sin_cpo_es_pendiente() -> None:
    assert _pendiente(1, date(2026, 1, 1)).pendiente is True
    assert _de_cpo(1, date(2026, 1, 1), "A").pendiente is False


def test_en_el_historico_los_pendientes_van_al_final_de_cada_mes() -> None:
    consumos = [
        _pendiente(1, date(2026, 11, 1), _OTRO_SERVICIO),
        _de_cpo(2, date(2026, 10, 1), "A"),
        _pendiente(3, date(2026, 11, 1)),
        _de_cpo(4, date(2026, 11, 1), "b"),
        _de_cpo(5, date(2026, 11, 1), "Á"),
        _pendiente(6, date(2026, 10, 1)),
    ]

    # Los pendientes de un mes, por servicio (cliente y nombre).
    assert [c.id for c in ordenar_consumos_de_persona(consumos)] == [5, 4, 3, 1, 2, 6]


def test_los_consumos_pendientes_se_ordenan_por_mes_descendente_y_nombre() -> None:
    def pendiente(id_pendiente: int, persona: Persona, mes: date) -> ConsumoPendiente:
        return ConsumoPendiente(
            id=id_pendiente, persona=persona, servicio=_SERVICIO, mes=mes, horas=Decimal(1)
        )

    pendientes = [
        pendiente(1, _ZOE, date(2026, 10, 1)),
        pendiente(2, _ZOE, date(2026, 11, 1)),
        pendiente(3, _ANA, date(2026, 10, 1)),
    ]

    assert [p.id for p in ordenar_consumos_pendientes(pendientes)] == [2, 3, 1]


def test_mensajes_de_los_errores_de_los_consumos_pendientes() -> None:
    casos = [
        (
            consumo_pendiente_no_encontrado(1),
            EntidadNoEncontradaError,
            "Consumo pendiente no encontrado",
        ),
        (
            consumo_pendiente_duplicado(),
            NombreDuplicadoError,
            "Ya hay horas pendientes de CPO de esa persona en ese mes.",
        ),
        (
            persona_no_asociada_al_servicio(),
            AsociacionInvalidaError,
            "La persona no está asociada al servicio.",
        ),
        (
            persona_con_consumos_pendientes_en_el_servicio(),
            EntidadConDependenciasError,
            "La persona tiene horas pendientes de CPO en este servicio.",
        ),
        (
            servicio_con_consumos_pendientes(),
            EntidadConDependenciasError,
            "El servicio tiene horas pendientes de CPO y no puede eliminarse.",
        ),
    ]

    for error, tipo, mensaje in casos:
        assert isinstance(error, tipo)
        assert str(error) == mensaje
