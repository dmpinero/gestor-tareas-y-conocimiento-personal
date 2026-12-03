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
    DECIMALES_EUROS,
    DECIMALES_HORAS,
    FACTURADO_MAXIMO,
    HORAS_MAXIMAS_CONSUMO,
    HORAS_MAXIMAS_CPO,
    LONGITUD_MAXIMA_CODIGO,
    LONGITUD_MAXIMA_DESCRIPCION,
    LONGITUD_MAXIMA_OBSERVACIONES,
    TARIFA_MAXIMA,
    DatosEconomicosCpo,
)
from gestor_tareas.interfaces.api.v1.esquemas.catalogos import PersonaSalidaEsquema
from gestor_tareas.interfaces.api.v1.esquemas.servicio import ServicioSalidaEsquema
from gestor_tareas.interfaces.api.v1.esquemas.texto import (
    PATRON_NO_VACIO,
    TextoObligatorio,
    recortar_espacios,
)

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


def _numero_o_nulo_a_decimal(valor: object) -> object:
    return None if valor is None else _numero_a_decimal(valor)


Tarifa = Annotated[
    Annotated[Decimal, Field(gt=0, le=TARIFA_MAXIMA, decimal_places=DECIMALES_EUROS)] | None,
    BeforeValidator(_numero_o_nulo_a_decimal),
    WithJsonSchema(
        {
            "anyOf": [
                {"type": "number", "exclusiveMinimum": 0, "maximum": float(TARIFA_MAXIMA)},
                {"type": "null"},
            ]
        }
    ),
]
Facturado = Annotated[
    Decimal,
    BeforeValidator(_numero_a_decimal),
    Field(ge=0, le=FACTURADO_MAXIMO, decimal_places=DECIMALES_EUROS),
    WithJsonSchema({"type": "number", "minimum": 0, "maximum": float(FACTURADO_MAXIMO)}),
]


def _recortar_o_nulo(valor: object) -> object:
    """Recorta el texto; si queda vacío, es null."""
    recortado = recortar_espacios(valor)
    return None if recortado == "" else recortado


Descripcion = Annotated[
    Annotated[str, Field(max_length=LONGITUD_MAXIMA_DESCRIPCION)] | None,
    BeforeValidator(_recortar_o_nulo),
]
Observaciones = Annotated[
    Annotated[str, Field(max_length=LONGITUD_MAXIMA_OBSERVACIONES)] | None,
    BeforeValidator(_recortar_o_nulo),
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


class _DatosEconomicosEsquema(BaseModel):
    """Datos económicos opcionales de una CPO. Lo que no viene toma su valor por
    defecto (también en la edición, que es un reemplazo completo)."""

    descripcion: Descripcion = Field(
        default=None, description="Se recorta; vacía es null. Hasta 500 caracteres."
    )
    tarifa: Tarifa = Field(
        default=None, description="€/h: > 0, con como mucho 2 decimales; null sin tarifa."
    )
    facturado: Facturado = Field(
        default=Decimal(0), description="€ facturados: ≥ 0, con como mucho 2 decimales."
    )
    observaciones: Observaciones = Field(
        default=None, description="Se recortan; vacías son null. Hasta 2000 caracteres."
    )

    def economicos(self) -> DatosEconomicosCpo:
        return DatosEconomicosCpo(
            descripcion=self.descripcion,
            tarifa=self.tarifa,
            facturado=self.facturado,
            observaciones=self.observaciones,
        )


class CpoCrearEsquema(_DatosEconomicosEsquema):
    """Cuerpo del alta de una CPO: al menos una persona, todas del servicio."""

    codigo: CodigoCpo
    horas: HorasCpo
    servicio_id: int
    personas: list[int] = Field(min_length=1)


class CpoActualizarEsquema(_DatosEconomicosEsquema):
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


class ConsumoPendienteCrearEsquema(ConsumoCrearEsquema):
    """Horas de un mes de una persona del servicio que aún no tienen CPO."""


class ConsumoPendienteActualizarEsquema(ConsumoActualizarEsquema):
    pass


class AsignarConsumoPendienteEsquema(BaseModel):
    cpo_id: int = Field(description="CPO del mismo servicio que tiene a la persona.")


class CpoResumenEsquema(BaseModel):
    id: int
    codigo: str
    horas: float
    servicio: ServicioSalidaEsquema
    personas: list[PersonaSalidaEsquema]
    horas_consumidas: float
    horas_restantes: float = Field(description="Horas - consumidas; negativa si está excedida.")
    excedida: bool
    descripcion: str | None
    tarifa: float | None = Field(description="€/h; null sin tarifa.")
    facturado: float
    observaciones: str | None
    importe: float | None = Field(description="Horas × tarifa (2 decimales); null sin tarifa.")
    pendiente_facturar: float | None = Field(description="Importe - facturado; null sin tarifa.")


class ConsumoCpoSalidaEsquema(BaseModel):
    id: int
    persona: PersonaSalidaEsquema
    mes: str = Field(description="`YYYY-MM`")
    horas: float


class CpoDetalleEsquema(CpoResumenEsquema):
    consumos: list[ConsumoCpoSalidaEsquema] = Field(
        description="Por mes descendente y después por nombre de la persona."
    )


class CpoDePersonaEsquema(CpoResumenEsquema):
    horas_persona: float = Field(description="Horas consumidas por la persona en la CPO.")


class CpoDeConsumoEsquema(BaseModel):
    id: int
    codigo: str
    horas: float
    tarifa: float | None
    horas_restantes_fin_mes: float = Field(
        description="Horas de la CPO - lo consumido en ella (todas las personas) hasta el "
        "mes del consumo inclusive."
    )
    servicio: ServicioSalidaEsquema


class ConsumoDePersonaSalidaEsquema(BaseModel):
    id: int
    mes: str = Field(description="`YYYY-MM`")
    horas: float
    pendiente: bool = Field(description="Horas pendientes de CPO (sin CPO).")
    servicio: ServicioSalidaEsquema
    cpo: CpoDeConsumoEsquema | None = Field(description="null si está pendiente de CPO.")


class ConsumoPendienteSalidaEsquema(BaseModel):
    id: int
    persona: PersonaSalidaEsquema
    mes: str = Field(description="`YYYY-MM`")
    horas: float
