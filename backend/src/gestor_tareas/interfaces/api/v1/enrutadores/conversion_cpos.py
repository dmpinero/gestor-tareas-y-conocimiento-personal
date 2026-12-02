"""Conversión de las CPOs, sus consumos y las horas pendientes de CPO del dominio a las
respuestas de la API (las usan los enrutadores de CPOs, servicios y personas)."""

from decimal import Decimal

from gestor_tareas.dominio.cpo.entidades import ConsumoDePersona, ConsumoPendiente, Cpo
from gestor_tareas.dominio.persona.entidades import Persona
from gestor_tareas.dominio.servicio.entidades import Servicio
from gestor_tareas.interfaces.api.v1.esquemas.catalogos import PersonaSalidaEsquema
from gestor_tareas.interfaces.api.v1.esquemas.cpo import (
    ConsumoCpoSalidaEsquema,
    ConsumoDePersonaSalidaEsquema,
    ConsumoPendienteSalidaEsquema,
    CpoDeConsumoEsquema,
    CpoDePersonaEsquema,
    CpoDetalleEsquema,
    CpoResumenEsquema,
    texto_de_mes,
)
from gestor_tareas.interfaces.api.v1.esquemas.servicio import ServicioSalidaEsquema


def persona_a_esquema(persona: Persona) -> PersonaSalidaEsquema:
    return PersonaSalidaEsquema(id=persona.id, nombre=persona.nombre)


def _servicio_a_esquema(servicio: Servicio) -> ServicioSalidaEsquema:
    return ServicioSalidaEsquema(id=servicio.id, cliente=servicio.cliente, nombre=servicio.nombre)


def _numero_o_nulo(valor: Decimal | None) -> float | None:
    return None if valor is None else float(valor)


def _campos_resumen(cpo: Cpo) -> dict:
    return {
        "id": cpo.id,
        "codigo": cpo.codigo,
        "horas": float(cpo.horas),
        "servicio": _servicio_a_esquema(cpo.servicio),
        "personas": [persona_a_esquema(p) for p in cpo.personas],
        "horas_consumidas": float(cpo.horas_consumidas),
        "horas_restantes": float(cpo.horas_restantes),
        "excedida": cpo.excedida,
        "descripcion": cpo.descripcion,
        "tarifa": _numero_o_nulo(cpo.tarifa),
        "facturado": float(cpo.facturado),
        "observaciones": cpo.observaciones,
        "importe": _numero_o_nulo(cpo.importe),
        "pendiente_facturar": _numero_o_nulo(cpo.pendiente_facturar),
    }


def cpo_a_resumen(cpo: Cpo) -> CpoResumenEsquema:
    return CpoResumenEsquema(**_campos_resumen(cpo))


def cpo_de_persona_a_esquema(cpo: Cpo, id_persona: int) -> CpoDePersonaEsquema:
    return CpoDePersonaEsquema(
        **_campos_resumen(cpo), horas_persona=float(cpo.horas_de_persona(id_persona))
    )


def cpo_a_detalle(cpo: Cpo) -> CpoDetalleEsquema:
    consumos = [
        ConsumoCpoSalidaEsquema(
            id=c.id,
            persona=persona_a_esquema(c.persona),
            mes=texto_de_mes(c.mes),
            horas=float(c.horas),
        )
        for c in cpo.consumos
    ]
    return CpoDetalleEsquema(**_campos_resumen(cpo), consumos=consumos)


def consumo_de_persona_a_esquema(consumo: ConsumoDePersona) -> ConsumoDePersonaSalidaEsquema:
    cpo = consumo.cpo
    return ConsumoDePersonaSalidaEsquema(
        id=consumo.id,
        mes=texto_de_mes(consumo.mes),
        horas=float(consumo.horas),
        pendiente=consumo.pendiente,
        servicio=_servicio_a_esquema(consumo.servicio),
        cpo=None
        if cpo is None
        else CpoDeConsumoEsquema(
            id=cpo.id,
            codigo=cpo.codigo,
            horas=float(cpo.horas),
            tarifa=_numero_o_nulo(cpo.tarifa),
            horas_restantes_fin_mes=float(cpo.horas_restantes_fin_mes),
            servicio=_servicio_a_esquema(cpo.servicio),
        ),
    )


def consumo_pendiente_a_esquema(pendiente: ConsumoPendiente) -> ConsumoPendienteSalidaEsquema:
    return ConsumoPendienteSalidaEsquema(
        id=pendiente.id,
        persona=persona_a_esquema(pendiente.persona),
        mes=texto_de_mes(pendiente.mes),
        horas=float(pendiente.horas),
    )
