"""Cuerpos y respuestas de los diagramas de Gantt y de su contenido.

Las fechas de las tareas viajan como "YYYY-MM-DD" (solo fechas reales del calendario)
y el progreso como entero JSON de 0 a 100. Las reglas que JSON Schema no puede
expresar (claves únicas, fechas en orden, padres y enlaces a tareas de la petición,
ciclos y enlaces repetidos) las comprueba el dominio con un 422.
"""

import re
from datetime import date
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    Field,
    PlainValidator,
    WithJsonSchema,
)

from gestor_tareas.dominio.gantt.entidades import (
    LONGITUD_MAXIMA_CLAVE,
    LONGITUD_MAXIMA_DESCRIPCION,
    LONGITUD_MAXIMA_NOMBRE,
    LONGITUD_MAXIMA_TEXTO,
    MAXIMO_ENLACES,
    MAXIMO_TAREAS,
    PROGRESO_MAXIMO,
    ColoresGantt,
    ContenidoGantt,
    EnlaceNuevo,
    TareaNueva,
    TipoEnlaceGantt,
    TipoTareaGantt,
)
from gestor_tareas.interfaces.api.v1.esquemas.tarea import PATRON_FECHA, FechaHoraLocal
from gestor_tareas.interfaces.api.v1.esquemas.texto import (
    PATRON_NO_VACIO,
    TextoObligatorio,
    recortar_espacios,
)

_PATRON_FECHA = re.compile(PATRON_FECHA)


def _recortar_o_nulo(valor: object) -> object:
    """Recorta el texto; si queda vacío, es null."""
    recortado = recortar_espacios(valor)
    return None if recortado == "" else recortado


def _normalizar_entero(valor: object) -> object:
    """Aplica la semántica de `integer` de JSON Schema: `3.0` es 3 y los booleanos no
    son enteros. El resto lo valida `int` en modo estricto."""
    if isinstance(valor, bool):
        raise ValueError("Debe ser un número entero.")
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return valor


NombreDiagrama = Annotated[
    TextoObligatorio,
    Field(min_length=1, max_length=LONGITUD_MAXIMA_NOMBRE, json_schema_extra=PATRON_NO_VACIO),
]
DescripcionDiagrama = Annotated[
    Annotated[str, Field(max_length=LONGITUD_MAXIMA_DESCRIPCION)] | None,
    BeforeValidator(_recortar_o_nulo),
]
ClaveTarea = Annotated[str, Field(min_length=1, max_length=LONGITUD_MAXIMA_CLAVE)]
TextoTarea = Annotated[
    TextoObligatorio,
    Field(min_length=1, max_length=LONGITUD_MAXIMA_TEXTO, json_schema_extra=PATRON_NO_VACIO),
]


def _validar_fecha(valor: object) -> date:
    """Solo se admite el texto "YYYY-MM-DD" de una fecha real del calendario."""
    if not isinstance(valor, str) or not _PATRON_FECHA.fullmatch(valor):
        raise ValueError("La fecha debe tener el formato YYYY-MM-DD")
    return date.fromisoformat(valor)


FechaTarea = Annotated[
    date,
    PlainValidator(_validar_fecha),
    WithJsonSchema({"type": "string", "pattern": PATRON_FECHA, "examples": ["2026-12-04"]}),
]
# Las restricciones van antes del `BeforeValidator` (ver `PrioridadEntera`).
Progreso = Annotated[
    int, Field(strict=True, ge=0, le=PROGRESO_MAXIMO), BeforeValidator(_normalizar_entero)
]


_PATRON_COLOR = r"^#[0-9a-fA-F]{6}$"


def _a_minusculas(valor: object) -> object:
    return valor.lower() if isinstance(valor, str) else valor


# El patrón se comprueba antes de pasar a minúsculas (ver `Progreso`).
ColorHex = Annotated[
    str,
    Field(strict=True, pattern=_PATRON_COLOR, examples=["#3b82f6"]),
    AfterValidator(_a_minusculas),
]


class ColoresGanttEsquema(BaseModel):
    """Colores "#rrggbb" de las barras: tareas sin padre, subtareas (tareas con padre),
    tareas resumen e hitos. Se guardan en minúsculas."""

    tarea: ColorHex
    subtarea: ColorHex
    resumen: ColorHex
    hito: ColorHex

    def a_dominio(self) -> ColoresGantt:
        return ColoresGantt(
            tarea=self.tarea, subtarea=self.subtarea, resumen=self.resumen, hito=self.hito
        )


class DiagramaEsquema(BaseModel):
    """Cuerpo del alta y de la edición de un diagrama."""

    nombre: NombreDiagrama = Field(description="Se recorta; único sin distinguir mayúsculas.")
    descripcion: DescripcionDiagrama = Field(
        default=None, description="Se recorta; vacía es null. Hasta 1000 caracteres."
    )


class TareaGanttEsquema(BaseModel):
    """Tarea del contenido. ``clave`` la identifica dentro de la petición; ``padre`` es
    la clave de otra tarea de la misma petición o null."""

    clave: ClaveTarea
    texto: TextoTarea
    inicio: FechaTarea
    fin: FechaTarea
    progreso: Progreso
    tipo: TipoTareaGantt
    padre: ClaveTarea | None = None

    def a_dominio(self) -> TareaNueva:
        return TareaNueva(
            clave=self.clave,
            texto=self.texto,
            inicio=self.inicio,
            fin=self.fin,
            progreso=self.progreso,
            tipo=self.tipo,
            padre=self.padre,
        )


class EnlaceGanttEsquema(BaseModel):
    """Enlace del contenido entre dos claves de la misma petición."""

    origen: ClaveTarea
    destino: ClaveTarea
    tipo: TipoEnlaceGantt

    def a_dominio(self) -> EnlaceNuevo:
        return EnlaceNuevo(origen=self.origen, destino=self.destino, tipo=self.tipo)


class ContenidoGanttEsquema(BaseModel):
    """Contenido completo del diagrama: reemplaza todas sus tareas y enlaces. El orden de
    ``tareas`` es el orden guardado."""

    tareas: list[TareaGanttEsquema] = Field(max_length=MAXIMO_TAREAS)
    enlaces: list[EnlaceGanttEsquema] = Field(max_length=MAXIMO_ENLACES)
    colores: ColoresGanttEsquema | None = Field(
        default=None, description="Si falta, se conservan los colores del diagrama."
    )

    def a_dominio(self) -> ContenidoGantt:
        return ContenidoGantt(
            tareas=tuple(t.a_dominio() for t in self.tareas),
            enlaces=tuple(e.a_dominio() for e in self.enlaces),
            colores=self.colores.a_dominio() if self.colores else None,
        )


class DiagramaResumenEsquema(BaseModel):
    id: int
    nombre: str
    descripcion: str | None
    num_tareas: int
    inicio: date | None = Field(description="Fecha mínima de inicio de sus tareas.")
    fin: date | None = Field(description="Fecha máxima de fin de sus tareas.")
    actualizado: FechaHoraLocal


class TareaGanttSalidaEsquema(BaseModel):
    id: int
    texto: str
    inicio: date
    fin: date
    progreso: int
    tipo: TipoTareaGantt
    padre: int | None


class EnlaceGanttSalidaEsquema(BaseModel):
    id: int
    origen: int
    destino: int
    tipo: TipoEnlaceGantt


class DiagramaSalidaEsquema(BaseModel):
    id: int
    nombre: str
    descripcion: str | None
    actualizado: FechaHoraLocal
    colores: ColoresGanttEsquema
    tareas: list[TareaGanttSalidaEsquema]
    enlaces: list[EnlaceGanttSalidaEsquema]
