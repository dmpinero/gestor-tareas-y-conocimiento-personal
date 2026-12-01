"""Cuerpos y respuestas de las CPOs y sus consumos.

Las horas viajan como número JSON: al entrar se convierten a ``Decimal`` (sin pasar
por la aritmética de coma flotante) y se exige que sean mayores que 0, con como mucho
2 decimales y sin pasar del máximo; al salir se devuelven como número.
"""

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, Field, WithJsonSchema

from gestor_tareas.dominio.cpo.entidades import (
    DECIMALES_HORAS,
    HORAS_MAXIMAS_CONSUMO,
    HORAS_MAXIMAS_CPO,
    LONGITUD_MAXIMA_CODIGO,
)
from gestor_tareas.interfaces.api.v1.esquemas.catalogos import PersonaSalidaEsquema
from gestor_tareas.interfaces.api.v1.esquemas.servicio import ServicioSalidaEsquema
from gestor_tareas.interfaces.api.v1.esquemas.texto import PATRON_NO_VACIO, TextoObligatorio

# Mes de un consumo: año de 4 cifras (1000–9999) y mes de 01 a 12.
PATRON_MES = r"^[1-9][0-9]{3}-(0[1-9]|1[0-2])$"


def _numero_a_decimal(valor: object) -> object:
    """Solo se admiten números JSON (no textos ni booleanos). Se convierten desde su
    representación decimal más corta, así 0.1 es exactamente Decimal("0.1")."""
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        raise ValueError("Debe ser un número.")
    return Decimal(str(valor))


HorasCpo = Annotated[
    Decimal,
    BeforeValidator(_numero_a_decimal),
    Field(gt=0, le=HORAS_MAXIMAS_CPO, decimal_places=DECIMALES_HORAS),
    WithJsonSchema({"type": "number", "exclusiveMinimum": 0, "maximum": float(HORAS_MAXIMAS_CPO)}),
]
HorasConsumo = Annotated[
    Decimal,
    BeforeValidator(_numero_a_decimal),
    Field(gt=0, le=HORAS_MAXIMAS_CONSUMO, decimal_places=DECIMALES_HORAS),
    WithJsonSchema(
        {"type": "number", "exclusiveMinimum": 0, "maximum": float(HORAS_MAXIMAS_CONSUMO)}
    ),
]

CodigoCpo = Annotated[
    TextoObligatorio,
    Field(min_length=1, max_length=LONGITUD_MAXIMA_CODIGO, json_schema_extra=PATRON_NO_VACIO),
]


def _primer_dia_del_mes(texto: str) -> date:
    anio, mes = texto.split("-")
    return date(int(anio), int(mes), 1)


MesConsumo = Annotated[str, Field(pattern=PATRON_MES), AfterValidator(_primer_dia_del_mes)]


def texto_de_mes(mes: date) -> str:
    return f"{mes.year:04d}-{mes.month:02d}"


class CpoCrearEsquema(BaseModel):
    """Cuerpo del alta de una CPO: al menos una persona, todas del servicio."""

    codigo: CodigoCpo
    horas: HorasCpo
    servicio_id: int
    personas: list[int] = Field(min_length=1)


class CpoActualizarEsquema(BaseModel):
    """Cuerpo de la edición de una CPO: su servicio no cambia."""

    codigo: CodigoCpo
    horas: HorasCpo
    personas: list[int] = Field(min_length=1)


class ConsumoCrearEsquema(BaseModel):
    persona_id: int
    mes: MesConsumo = Field(description="Mes del consumo, `YYYY-MM`.")
    horas: HorasConsumo


class ConsumoActualizarEsquema(BaseModel):
    horas: HorasConsumo


class CpoResumenEsquema(BaseModel):
    id: int
    codigo: str
    horas: float
    servicio: ServicioSalidaEsquema
    personas: list[PersonaSalidaEsquema]
    horas_consumidas: float
    horas_restantes: float = Field(description="Horas - consumidas; negativa si está excedida.")
    excedida: bool


class ConsumoCpoSalidaEsquema(BaseModel):
    id: int
    persona: PersonaSalidaEsquema
    mes: str = Field(description="`YYYY-MM`")
    horas: float


class CpoDetalleEsquema(CpoResumenEsquema):
    consumos: list[ConsumoCpoSalidaEsquema] = Field(
        description="Por mes descendente y después por nombre de la persona."
    )


class CpoDeConsumoEsquema(BaseModel):
    id: int
    codigo: str
    servicio: ServicioSalidaEsquema


class ConsumoDePersonaSalidaEsquema(BaseModel):
    id: int
    mes: str = Field(description="`YYYY-MM`")
    horas: float
    cpo: CpoDeConsumoEsquema
