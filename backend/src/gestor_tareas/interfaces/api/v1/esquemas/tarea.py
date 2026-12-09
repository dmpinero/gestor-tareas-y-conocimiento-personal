import re
from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    PlainValidator,
    WithJsonSchema,
    model_validator,
)

from gestor_tareas.dominio.tarea.entidades import TipoTarea
from gestor_tareas.interfaces.api.v1.esquemas.catalogos import NombreSubestado
from gestor_tareas.interfaces.api.v1.esquemas.comentario import (
    LONGITUD_MAXIMA_HTML,
    LONGITUD_MAXIMA_VISIBLE,
    InstanteUtc,
    TextoComentario,
)
from gestor_tareas.interfaces.api.v1.esquemas.grupo_estados import (
    EstadoDeTareaEsquema,
    GrupoEstadosDeTareaEsquema,
    IdEntero,
)
from gestor_tareas.interfaces.api.v1.esquemas.texto import (
    PATRON_NO_VACIO,
    TextoObligatorio,
    recortar_espacios,
)
from gestor_tareas.interfaces.api.v1.esquemas.workflows import WorkflowDeTareaEsquema

# Fecha y hora local en ISO 8601 sin zona horaria: "YYYY-MM-DDTHH:MM:SS", con una
# fracción de segundo opcional que se descarta. El patrón solo admite fechas reales
# del calendario (incluido el 29 de febrero de los años bisiestos) para que el
# contrato OpenAPI describa exactamente lo que acepta la API.
_ANIO = r"(?:\d{3}[1-9]|\d{2}[1-9]\d|\d[1-9]\d{2}|[1-9]\d{3})"
_ANIO_BISIESTO = r"(?:\d{2}(?:0[48]|[2468][048]|[13579][26])|(?:0[48]|[2468][048]|[13579][26])00)"
_FECHA = (
    rf"(?:{_ANIO}-(?:(?:0[13578]|1[02])-(?:0[1-9]|[12]\d|3[01])"
    r"|(?:0[469]|11)-(?:0[1-9]|[12]\d|30)"
    r"|02-(?:0[1-9]|1\d|2[0-8]))"
    rf"|{_ANIO_BISIESTO}-02-29)"
)
_HORA = r"(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,6})?"
PATRON_FECHA_HORA = rf"^{_FECHA}T{_HORA}$"
# Solo la fecha ("YYYY-MM-DD"), con las mismas fechas reales del calendario.
PATRON_FECHA = rf"^{_FECHA}$"
_PATRON_FECHA_HORA = re.compile(PATRON_FECHA_HORA)


def _validar_fecha_hora(valor: object) -> datetime:
    """Convierte la fecha y hora recibida en un ``datetime`` sin zona horaria.

    Es la hora local tal como la escribe la persona usuaria. Un
    valor con zona horaria (``Z`` o ``+01:00``) se rechaza con 422 en vez de
    convertirlo, porque no hay una zona de referencia a la que traducirlo. La
    precisión es de segundos, como el formulario y la columna ``DATETIME``: los
    microsegundos se descartan para que la respuesta salga siempre como
    ``YYYY-MM-DDTHH:MM:SS``.
    """
    if isinstance(valor, datetime) and valor.tzinfo is None:
        return valor.replace(microsecond=0)
    if not isinstance(valor, str) or not _PATRON_FECHA_HORA.fullmatch(valor):
        raise ValueError("La fecha y hora debe tener el formato YYYY-MM-DDTHH:MM:SS sin zona")
    return datetime.fromisoformat(valor).replace(microsecond=0)


FechaHoraLocal = Annotated[
    datetime,
    PlainValidator(_validar_fecha_hora),
    PlainSerializer(
        lambda valor: valor.isoformat(timespec="seconds"), return_type=str, when_used="json"
    ),
    WithJsonSchema(
        {
            "type": "string",
            "pattern": PATRON_FECHA_HORA,
            "description": "Fecha y hora local sin zona horaria (YYYY-MM-DDTHH:MM:SS).",
            "examples": ["2026-11-09T10:30:00"],
        }
    ),
]


# Nombres de etiqueta y de persona: mismo enfoque que `nombre` (recorte con los
# espacios de JSON Schema y `pattern: "\\S"` publicado en cada elemento).
NombreEtiqueta = Annotated[
    TextoObligatorio, Field(min_length=1, max_length=50, json_schema_extra=PATRON_NO_VACIO)
]
NombrePersona = Annotated[
    TextoObligatorio, Field(min_length=1, max_length=100, json_schema_extra=PATRON_NO_VACIO)
]


def _normalizar_prioridad(valor: object) -> object:
    """Aplica la semántica de `integer` de JSON Schema.

    `3.0` es un entero válido y se convierte en 3; los booleanos no son enteros
    (en Python `True` es un `int`, así que se rechazan explícitamente). El resto
    lo valida `int` en modo estricto, que rechaza cadenas como `"2"` y `2.5`.
    """
    if isinstance(valor, bool):
        raise ValueError("La prioridad debe ser un número entero.")
    if isinstance(valor, float) and valor.is_integer():
        return int(valor)
    return valor


# Los límites van antes del `BeforeValidator`: en el orden inverso Pydantic
# publica `ge`/`le` en el JSON Schema en lugar de `minimum`/`maximum`.
PrioridadEntera = Annotated[
    int, Field(strict=True, ge=1, le=5), BeforeValidator(_normalizar_prioridad)
]


def _texto_opcional(valor: object) -> object:
    """Recorta el texto como los obligatorios; si queda vacío, se guarda ``None``.

    Así un texto vacío o formado solo por espacios equivale a no indicarlo, y la
    API no guarda ni devuelve cadenas vacías en los campos opcionales.
    """
    recortado = recortar_espacios(valor)
    return None if recortado == "" else recortado


# El límite se aplica tras recortar y solo al texto; `None` siempre se admite.
DescripcionOportunidad = Annotated[
    Annotated[str, Field(max_length=200)] | None, BeforeValidator(_texto_opcional)
]
ObservacionesOportunidad = Annotated[
    Annotated[str, Field(max_length=5000)] | None, BeforeValidator(_texto_opcional)
]


class OportunidadEsquema(BaseModel):
    """Datos de una tarea de tipo oportunidad."""

    codigo: TextoObligatorio = Field(min_length=1, max_length=10, json_schema_extra=PATRON_NO_VACIO)
    descripcion: DescripcionOportunidad = Field(
        default=None, description="Opcional. Vacía o solo con espacios se guarda como null."
    )
    observaciones: ObservacionesOportunidad = Field(
        default=None, description="Opcional. Vacías o solo con espacios se guardan como null."
    )


class OportunidadSalidaEsquema(BaseModel):
    codigo: str
    descripcion: str | None
    observaciones: str | None


def _validar_tipo_tarea(valor: object) -> TipoTarea:
    """Solo admite los valores de `TipoTarea` como cadenas (otro valor → 422)."""
    if not isinstance(valor, str):
        raise ValueError("El tipo de tarea debe ser una cadena.")
    return TipoTarea(valor)


# Se publica en línea con sus valores. El tipo anotado es `str` (y no el enum)
# porque FastAPI registra como componente del contrato cualquier `Enum` que
# encuentre en las anotaciones, aunque nada lo referencie, y con la documentación
# interna del dominio. El valor validado sí es un `TipoTarea` (un `StrEnum`, que
# también es `str`).
TipoTareaEsquema = Annotated[
    str,
    PlainValidator(_validar_tipo_tarea),
    WithJsonSchema({"type": "string", "enum": [tipo.value for tipo in TipoTarea]}),
]


# Campo con los datos de cada tipo de tarea. Un tipo nuevo añade aquí su campo
# (con su esquema en `TareaCrearEsquema`) y la regla de abajo se aplica sola.
_CAMPO_DE_DATOS_POR_TIPO: dict[TipoTarea, str] = {TipoTarea.OPORTUNIDAD: "oportunidad"}


def _regla_tipo_y_datos_en_el_contrato() -> dict:
    """Publica en el contrato la regla que valida `_datos_segun_el_tipo`.

    Cada rama del `anyOf` es un caso válido: sin tipo y sin los datos de ningún
    tipo, o un tipo con sus datos obligatorios (y sin los de los demás tipos).
    """
    # `{"type": "null"}` y no `{"const": None}`: FastAPI quita los valores None al
    # generar el OpenAPI, y `const` desaparecería.
    nulo = {"type": "null"}
    campos = _CAMPO_DE_DATOS_POR_TIPO.values()
    sin_tipo = {"properties": {"tipo": nulo, **{c: nulo for c in campos}}}
    ramas = [sin_tipo]
    for tipo, campo in _CAMPO_DE_DATOS_POR_TIPO.items():
        otros = {otro: nulo for otro in campos if otro != campo}
        ramas.append(
            {
                "properties": {"tipo": {"const": tipo.value}, campo: {"type": "object"}, **otros},
                "required": ["tipo", campo],
            }
        )
    return {"anyOf": ramas}


class TareaCrearEsquema(BaseModel):
    model_config = ConfigDict(json_schema_extra=_regla_tipo_y_datos_en_el_contrato())

    nombre: TextoObligatorio = Field(
        min_length=1, max_length=200, json_schema_extra=PATRON_NO_VACIO
    )
    prioridad: PrioridadEntera | None = None
    descripcion: TextoObligatorio = Field(
        min_length=1, max_length=500, json_schema_extra=PATRON_NO_VACIO
    )
    fecha_creacion: FechaHoraLocal
    fecha_vencimiento: FechaHoraLocal | None = Field(
        default=None,
        description="Opcional. Si se indica, no puede ser anterior a fecha_creacion (422).",
    )
    etiquetas: list[NombreEtiqueta] = Field(default_factory=list)
    asignados: list[NombrePersona] = Field(default_factory=list)
    tipo: TipoTareaEsquema | None = Field(
        default=None, description="Opcional. Con un tipo, sus datos son obligatorios (422)."
    )
    oportunidad: OportunidadEsquema | None = Field(
        default=None,
        description='Obligatoria si tipo es "oportunidad"; si no, debe ser null (422).',
    )
    grupo_estados_id: IdEntero | None = Field(
        default=None,
        description=(
            "Opcional. Grupo de estados de la tarea: al asignarlo queda en su primer "
            "estado, y si ya era su grupo conserva el estado. Sin él (o null), la tarea "
            "queda sin grupo ni estado. 422 si el grupo no existe o no tiene estados."
        ),
    )
    workflow_id: IdEntero | None = Field(
        default=None,
        description=(
            "Opcional. Workflow de la tarea: si es distinto del que tenía (también si no "
            "tenía ninguno), la tarea recibe una subtarea pendiente por cada paso del "
            "workflow, que se muestran en el orden de los pasos; con el mismo workflow, "
            "o sin él (o null), sus subtareas no cambian. Sin él, la tarea queda sin "
            "workflow. 422 si el workflow no existe."
        ),
    )
    subestado: NombreSubestado | None = Field(
        default=None,
        description=(
            "Opcional. Nombre del subestado de la tarea (como mucho uno), con las mismas "
            "reglas que cada etiqueta: se busca en el catálogo de subestados sin "
            "distinguir mayúsculas (se conserva la grafía guardada) y se da de alta si "
            "no existe. null deja la tarea sin subestado."
        ),
    )

    @model_validator(mode="after")
    def _datos_segun_el_tipo(self) -> Self:
        for tipo, campo in _CAMPO_DE_DATOS_POR_TIPO.items():
            tiene_datos = getattr(self, campo) is not None
            if self.tipo is tipo and not tiene_datos:
                raise ValueError(
                    f"Los datos de la {campo} son obligatorios si el tipo es «{tipo.value}»."
                )
            if self.tipo is not tipo and tiene_datos:
                raise ValueError(
                    f"Los datos de la {campo} solo se admiten si el tipo es «{tipo.value}»."
                )
        return self

    @model_validator(mode="after")
    def _vencimiento_no_anterior_a_creacion(self) -> Self:
        # JSON Schema no puede comparar dos campos: la regla solo se documenta en
        # la descripción de `fecha_vencimiento` del contrato OpenAPI.
        if self.fecha_vencimiento is not None and self.fecha_vencimiento < self.fecha_creacion:
            raise ValueError(
                "La fecha de vencimiento no puede ser anterior a la fecha de creación."
            )
        return self


class TareaActualizarEsquema(TareaCrearEsquema):
    """Cuerpo de la edición: los mismos campos y validaciones que el alta.

    Todos los campos se sustituyen salvo ``subestado``: si falta, la tarea conserva
    el que tenía; con null queda sin subestado.

    Ni el alta ni la edición reciben ``completada`` ni ``subtareas``: como cualquier
    campo desconocido, se descartan. El estado solo cambia con
    ``TareaCompletadaEsquema`` y las subtareas con sus propias operaciones.
    """

    subestado: NombreSubestado | None = Field(
        default=None,
        description=(
            "Opcional. Nombre del subestado de la tarea (como mucho uno), con las mismas "
            "reglas que en el alta. Es el único campo que no se sustituye si falta: sin "
            "él, la tarea conserva su subestado; con null queda sin subestado."
        ),
    )


class TareaSubestadoEsquema(BaseModel):
    """Cuerpo del cambio de subestado de una tarea: solo cambia el subestado."""

    subestado: NombreSubestado | None = Field(
        description=(
            "Obligatorio. Nombre del nuevo subestado, con las mismas reglas que en el "
            "alta (se busca en el catálogo sin distinguir mayúsculas y se da de alta si "
            "no existe), o null para dejar la tarea sin subestado."
        ),
    )


class TareaVencimientoEsquema(BaseModel):
    """Cuerpo del cambio de solo la fecha de vencimiento. Es obligatoria: null o
    un formato que no sea YYYY-MM-DDTHH:MM:SS se rechazan con 422."""

    fecha_vencimiento: FechaHoraLocal = Field(
        description="No puede ser anterior a fecha_creacion (422)."
    )


class TareaCompletadaEsquema(BaseModel):
    """Cuerpo del cambio de estado. Solo admite ``true`` o ``false`` de JSON: una
    cadena como ``"true"``, un número o ``null`` se rechazan con 422."""

    completada: bool = Field(strict=True)


class TareaHibernarEsquema(BaseModel):
    """Cuerpo de la hibernación de una tarea: un comentario opcional."""

    comentario: (
        Annotated[
            TextoComentario,
            Field(
                min_length=1,
                max_length=LONGITUD_MAXIMA_HTML,
                json_schema_extra=PATRON_NO_VACIO,
            ),
        ]
        | None
    ) = Field(
        default=None,
        description="Opcional. Comentario que se añade al histórico de la tarea, como "
        "uno normal, con el instante de la hibernación; null o sin indicar, no se añade "
        "ninguno. Sigue las mismas reglas que el texto del alta de un comentario: HTML "
        "que se guarda saneado, con 1 a "
        f"{LONGITUD_MAXIMA_VISIBLE} caracteres visibles (salvo que tenga alguna imagen) "
        f"y como mucho {LONGITUD_MAXIMA_HTML} de HTML saneado (422 si no; también si es "
        "una cadena vacía o solo con espacios).",
    )


class TareaVincularEsquema(BaseModel):
    """Cuerpo de la vinculación: los ids de una o varias tareas existentes que se
    vinculan con la tarea, en los dos sentidos."""

    ids: list[IdEntero] = Field(
        min_length=1,
        description=(
            "Ids de las tareas que se vinculan (al menos uno). Los repetidos y los ya "
            "vinculados se ignoran. Si alguno no existe, 404 sin vincular ninguno; si "
            "incluye la propia tarea, 422."
        ),
    )


class SubtareaCrearEsquema(BaseModel):
    """Cuerpo del alta de una subtarea. ``asignado`` sigue las mismas reglas que
    cada elemento de ``asignados`` de una tarea."""

    nombre: TextoObligatorio = Field(
        min_length=1, max_length=200, json_schema_extra=PATRON_NO_VACIO
    )
    asignado: NombrePersona | None = Field(
        default=None,
        description="Opcional. Persona del catálogo; si no existe, se da de alta.",
    )
    prioridad: PrioridadEntera | None = None
    fecha_vencimiento: FechaHoraLocal | None = Field(
        default=None,
        description="Opcional. Fecha y hora local de vencimiento de la subtarea, en el "
        "mismo formato que la de la tarea. No se valida contra las fechas de la tarea.",
    )


class SubtareaEditarEsquema(SubtareaCrearEsquema):
    """Cuerpo de la edición de una subtarea: los mismos campos y validaciones que el
    alta. Es un reemplazo completo: si ``asignado``, ``prioridad`` o
    ``fecha_vencimiento`` faltan o son ``null``, se vacían. El estado resuelta no
    cambia."""


class SubtareaResueltaEsquema(BaseModel):
    """Cuerpo del cambio de estado de una subtarea. Solo admite ``true`` o
    ``false`` de JSON: una cadena, un número o ``null`` se rechazan con 422."""

    resuelta: bool = Field(strict=True)


class SubtareaSalidaEsquema(BaseModel):
    id: int
    nombre: str
    asignado: str | None
    prioridad: int | None
    resuelta: bool
    comentarios: int = Field(description="Número de comentarios de la subtarea.")
    fecha_vencimiento: FechaHoraLocal | None = Field(
        description="Fecha y hora local de vencimiento de la subtarea, o null si no "
        "tiene. Al reanudar la tarea hibernada se corre lo mismo que la de la tarea."
    )


class TareaSalidaEsquema(BaseModel):
    id: int
    nombre: str
    prioridad: int | None
    descripcion: str
    fecha_creacion: FechaHoraLocal
    fecha_vencimiento: FechaHoraLocal | None
    etiquetas: list[str]
    asignados: list[str]
    tipo: TipoTareaEsquema | None
    oportunidad: OportunidadSalidaEsquema | None
    completada: bool
    subtareas: list[SubtareaSalidaEsquema] = Field(
        description="Subtareas de la tarea; vacía si no tiene. Primero las que nacen "
        "de un paso de su workflow, en el orden actual de esos pasos (reordenar los "
        "pasos del workflow las reordena); después las demás (añadidas a mano, de un "
        "paso eliminado o de otro workflow), por orden de alta. Al asignarle un "
        "workflow distinto del que tenía, la tarea recibe una subtarea por cada paso "
        "del workflow."
    )
    grupo_estados: GrupoEstadosDeTareaEsquema | None = Field(
        description="Grupo de estados de la tarea, o null si no tiene."
    )
    estado: EstadoDeTareaEsquema | None = Field(
        description="Estado de su grupo en el que está la tarea, o null si no tiene grupo."
    )
    workflow: WorkflowDeTareaEsquema | None = Field(
        description="Workflow de la tarea, o null si no tiene."
    )
    subestado: str | None = Field(
        default=None, description="Nombre del subestado de la tarea, o null si no tiene."
    )
    congelada_en: InstanteUtc | None = Field(
        default=None,
        description="Instante en UTC desde el que el contador de vencimiento de la "
        "tarea está congelado, o null si no lo está. Una tarea está congelada mientras "
        "está completada o en un estado llamado DONE (sin distinguir mayúsculas, en "
        "cualquier grupo); lo pone el servidor al congelarse, se conserva al pasar de "
        "completada a DONE o al revés y al cambiar el vencimiento, y vuelve a null al "
        "dejar de estar completada y en DONE. El tiempo congelado es la diferencia "
        "entre `fecha_vencimiento` (hora local) y este instante.",
    )
    hibernada_desde: InstanteUtc | None = Field(
        default=None,
        description="Instante en UTC desde el que la tarea está hibernada (su contador "
        "de vencimiento no corre), o null si no lo está. Lo pone el servidor al "
        "hibernarla y vuelve a null al reanudarla, que corre `fecha_vencimiento` el "
        "tiempo que ha estado hibernada. Es independiente de `congelada_en`: completar, "
        "dejar pendiente o cambiar de estado la tarea no la reanuda.",
    )
    vinculadas: list[int] = Field(
        default_factory=list,
        description="Ids de las tareas vinculadas con esta, en orden ascendente; vacía "
        "si no tiene. El vínculo es simple y en los dos sentidos: la tarea aparece "
        "también en las `vinculadas` de cada una de ellas. Al borrar una tarea "
        "desaparece de las `vinculadas` de las demás.",
    )
