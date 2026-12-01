from typing import Annotated

from pydantic import BaseModel, Field

from gestor_tareas.dominio.servicio.entidades import (
    LONGITUD_MAXIMA_CLIENTE,
    LONGITUD_MAXIMA_NOMBRE,
)
from gestor_tareas.interfaces.api.v1.esquemas.texto import PATRON_NO_VACIO, TextoObligatorio

# Cliente y nombre de un servicio: se recortan los espacios de los extremos y quedan
# de 1 a 200 caracteres (`pattern: "\\S"` en el contrato).
ClienteServicio = Annotated[
    TextoObligatorio,
    Field(min_length=1, max_length=LONGITUD_MAXIMA_CLIENTE, json_schema_extra=PATRON_NO_VACIO),
]
NombreServicio = Annotated[
    TextoObligatorio,
    Field(min_length=1, max_length=LONGITUD_MAXIMA_NOMBRE, json_schema_extra=PATRON_NO_VACIO),
]


class ServicioEsquema(BaseModel):
    """Cuerpo del alta y de la edición de un servicio."""

    cliente: ClienteServicio
    nombre: NombreServicio


class ServicioSalidaEsquema(BaseModel):
    id: int
    cliente: str
    nombre: str


class PersonasServicioEsquema(BaseModel):
    """Cuerpo del cambio de las personas de un servicio: el conjunto completo (los ids
    repetidos se ignoran; una lista vacía las quita todas)."""

    personas: list[int]
