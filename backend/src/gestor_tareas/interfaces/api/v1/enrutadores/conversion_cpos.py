"""Conversión de las CPOs y sus consumos del dominio a las respuestas de la API (las
usan los enrutadores de CPOs, servicios y personas)."""

from gestor_tareas.dominio.cpo.entidades import ConsumoDePersona, Cpo
from gestor_tareas.dominio.persona.entidades import Persona
from gestor_tareas.dominio.servicio.entidades import Servicio
from gestor_tareas.interfaces.api.v1.esquemas.catalogos import PersonaSalidaEsquema
from gestor_tareas.interfaces.api.v1.esquemas.cpo import (
    ConsumoCpoSalidaEsquema,
    ConsumoDePersonaSalidaEsquema,
    CpoDeConsumoEsquema,
    CpoDetalleEsquema,
    CpoResumenEsquema,
    texto_de_mes,
)
from gestor_tareas.interfaces.api.v1.esquemas.servicio import ServicioSalidaEsquema


def persona_a_esquema(persona: Persona) -> PersonaSalidaEsquema:
    return PersonaSalidaEsquema(id=persona.id, nombre=persona.nombre)


def _servicio_a_esquema(servicio: Servicio) -> ServicioSalidaEsquema:
    return ServicioSalidaEsquema(id=servicio.id, cliente=servicio.cliente, nombre=servicio.nombre)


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
    }


def cpo_a_resumen(cpo: Cpo) -> CpoResumenEsquema:
    return CpoResumenEsquema(**_campos_resumen(cpo))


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
    return ConsumoDePersonaSalidaEsquema(
        id=consumo.id,
        mes=texto_de_mes(consumo.mes),
        horas=float(consumo.horas),
        cpo=CpoDeConsumoEsquema(
            id=consumo.cpo.id,
            codigo=consumo.cpo.codigo,
            servicio=_servicio_a_esquema(consumo.cpo.servicio),
        ),
    )
