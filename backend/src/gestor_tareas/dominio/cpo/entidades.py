from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from gestor_tareas.dominio.nombres_catalogo import clave_sin_mayusculas_ni_acentos
from gestor_tareas.dominio.persona.entidades import Persona
from gestor_tareas.dominio.servicio.entidades import Servicio

LONGITUD_MAXIMA_CODIGO = 50
# Horas de una CPO y de un consumo: más de 0, con como mucho 2 decimales.
HORAS_MAXIMAS_CPO = Decimal("99999.99")
HORAS_MAXIMAS_CONSUMO = Decimal("9999.99")
DECIMALES_HORAS = 2


@dataclass(frozen=True)
class ConsumoCpo:
    """Horas que una persona descuenta de una CPO en un mes (el día 1 de ese mes). Hay
    como mucho uno por CPO, persona y mes."""

    id: int
    persona: Persona
    mes: date
    horas: Decimal


@dataclass(frozen=True)
class Cpo:
    """Bolsa de horas de un servicio, con una o más personas de ese servicio que la van
    consumiendo mes a mes. El código es único sin distinguir mayúsculas y el servicio
    no cambia tras el alta. Consumir más horas de las que tiene se permite: queda
    ``excedida``."""

    id: int
    codigo: str
    horas: Decimal
    servicio: Servicio
    personas: tuple[Persona, ...]
    consumos: tuple[ConsumoCpo, ...]

    @property
    def horas_consumidas(self) -> Decimal:
        return sum((c.horas for c in self.consumos), Decimal(0))

    @property
    def horas_restantes(self) -> Decimal:
        """Puede ser negativa si la CPO está excedida."""
        return self.horas - self.horas_consumidas

    @property
    def excedida(self) -> bool:
        return self.horas_consumidas > self.horas


@dataclass(frozen=True)
class CpoDeConsumo:
    """La CPO de un consumo en el histórico de una persona."""

    id: int
    codigo: str
    servicio: Servicio


@dataclass(frozen=True)
class ConsumoDePersona:
    """Un consumo en el histórico de una persona."""

    id: int
    mes: date
    horas: Decimal
    cpo: CpoDeConsumo


def _clave_texto(texto: str) -> tuple[str, str]:
    return clave_sin_mayusculas_ni_acentos(texto), texto


def ordenar_cpos(cpos: Iterable[Cpo]) -> list[Cpo]:
    """Ordena por servicio (cliente y nombre) y después por código, sin distinguir
    mayúsculas ni acentos; la grafía y, por último, los ids desempatan."""
    return sorted(
        cpos,
        key=lambda c: (
            *_clave_texto(c.servicio.cliente),
            *_clave_texto(c.servicio.nombre),
            c.servicio.id,
            *_clave_texto(c.codigo),
            c.id,
        ),
    )


def ordenar_consumos(consumos: Iterable[ConsumoCpo]) -> list[ConsumoCpo]:
    """Ordena por mes descendente y después por nombre de la persona (sin mayúsculas
    ni acentos)."""
    return sorted(
        consumos,
        key=lambda c: (-c.mes.toordinal(), *_clave_texto(c.persona.nombre), c.persona.id, c.id),
    )


def ordenar_consumos_de_persona(consumos: Iterable[ConsumoDePersona]) -> list[ConsumoDePersona]:
    """Ordena por mes descendente y después por código de la CPO (sin mayúsculas ni
    acentos)."""
    return sorted(
        consumos, key=lambda c: (-c.mes.toordinal(), *_clave_texto(c.cpo.codigo), c.cpo.id, c.id)
    )
