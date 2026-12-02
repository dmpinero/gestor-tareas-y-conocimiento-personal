from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from gestor_tareas.dominio.nombres_catalogo import clave_sin_mayusculas_ni_acentos
from gestor_tareas.dominio.persona.entidades import Persona
from gestor_tareas.dominio.servicio.entidades import Servicio

LONGITUD_MAXIMA_CODIGO = 50
# Horas de una CPO y de un consumo: más de 0, con como mucho 2 decimales.
HORAS_MAXIMAS_CPO = Decimal("99999.99")
HORAS_MAXIMAS_CONSUMO = Decimal("9999.99")
DECIMALES_HORAS = 2
# Datos económicos de una CPO: tarifa (€/h, > 0) y facturado (€, ≥ 0), con como mucho
# 2 decimales, y textos libres recortados.
TARIFA_MAXIMA = Decimal("9999.99")
FACTURADO_MAXIMO = Decimal("99999999.99")
DECIMALES_EUROS = 2
LONGITUD_MAXIMA_DESCRIPCION = 500
LONGITUD_MAXIMA_OBSERVACIONES = 2000
_CENTIMO = Decimal("0.01")


@dataclass(frozen=True)
class DatosEconomicosCpo:
    """Descripción, tarifa (€/h, opcional), facturado (€) y observaciones de una CPO."""

    descripcion: str | None = None
    tarifa: Decimal | None = None
    facturado: Decimal = Decimal(0)
    observaciones: str | None = None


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
    ``excedida``. Sin tarifa no hay importe ni pendiente de facturar."""

    id: int
    codigo: str
    horas: Decimal
    servicio: Servicio
    personas: tuple[Persona, ...]
    consumos: tuple[ConsumoCpo, ...]
    descripcion: str | None = None
    tarifa: Decimal | None = None
    facturado: Decimal = Decimal(0)
    observaciones: str | None = None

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

    @property
    def importe(self) -> Decimal | None:
        """Horas × tarifa redondeado a 2 decimales (la mitad hacia arriba); ``None`` sin
        tarifa."""
        if self.tarifa is None:
            return None
        return (self.horas * self.tarifa).quantize(_CENTIMO, rounding=ROUND_HALF_UP)

    @property
    def pendiente_facturar(self) -> Decimal | None:
        """Importe - facturado (negativo si se facturó de más); ``None`` sin tarifa."""
        importe = self.importe
        return None if importe is None else importe - self.facturado

    def horas_de_persona(self, id_persona: int) -> Decimal:
        """Horas que la persona lleva consumidas de la CPO."""
        return sum((c.horas for c in self.consumos if c.persona.id == id_persona), Decimal(0))

    def horas_restantes_al_final_de(self, mes: date) -> Decimal:
        """Horas de la CPO - lo consumido en ella por todas sus personas hasta ese mes
        inclusive (negativa si se excedió)."""
        return self.horas - sum((c.horas for c in self.consumos if c.mes <= mes), Decimal(0))


@dataclass(frozen=True)
class ConsumoPendiente:
    """Horas «Pdte CPO»: las que una persona de un servicio consume en un mes (el día 1)
    sin CPO todavía, hasta que se asignan a una CPO del servicio. Hay como mucho uno
    por servicio, persona y mes."""

    id: int
    persona: Persona
    servicio: Servicio
    mes: date
    horas: Decimal


@dataclass(frozen=True)
class CpoDeConsumo:
    """La CPO de un consumo en el histórico de una persona, con lo que le queda al final
    del mes del consumo (contando a todas sus personas)."""

    id: int
    codigo: str
    horas: Decimal
    tarifa: Decimal | None
    horas_restantes_fin_mes: Decimal
    servicio: Servicio


@dataclass(frozen=True)
class ConsumoDePersona:
    """Un consumo en el histórico de una persona: de una CPO o, sin ella, pendiente de
    CPO en un servicio."""

    id: int
    mes: date
    horas: Decimal
    servicio: Servicio
    cpo: CpoDeConsumo | None

    @property
    def pendiente(self) -> bool:
        return self.cpo is None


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


def ordenar_consumos_pendientes(pendientes: Iterable[ConsumoPendiente]) -> list[ConsumoPendiente]:
    """Ordena por mes descendente y después por nombre de la persona (sin mayúsculas ni
    acentos)."""
    return sorted(
        pendientes,
        key=lambda p: (-p.mes.toordinal(), *_clave_texto(p.persona.nombre), p.persona.id, p.id),
    )


def _clave_de_consumo_de_persona(consumo: ConsumoDePersona) -> tuple:
    if consumo.cpo is not None:
        return (0, *_clave_texto(consumo.cpo.codigo), consumo.cpo.id, consumo.id)
    servicio = consumo.servicio
    return (
        1,
        *_clave_texto(servicio.cliente),
        *_clave_texto(servicio.nombre),
        servicio.id,
        consumo.id,
    )


def ordenar_consumos_de_persona(consumos: Iterable[ConsumoDePersona]) -> list[ConsumoDePersona]:
    """Ordena por mes descendente; dentro de cada mes, primero los consumos de CPO por
    código de la CPO y al final los pendientes por servicio (cliente y nombre), sin
    mayúsculas ni acentos."""
    return sorted(consumos, key=lambda c: (-c.mes.toordinal(), *_clave_de_consumo_de_persona(c)))
