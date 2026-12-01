from collections.abc import Callable
from dataclasses import asdict

from fastapi import APIRouter, Depends, Response, status
from fastapi.exceptions import RequestValidationError
from sqlalchemy.orm import Session

from gestor_tareas.aplicacion.tarea.actualizar_tarea import ActualizarTarea
from gestor_tareas.aplicacion.tarea.anadir_subtarea import AnadirSubtarea
from gestor_tareas.aplicacion.tarea.cambiar_estado import CambiarEstadoTarea
from gestor_tareas.aplicacion.tarea.cambiar_subestado import CambiarSubestadoTarea
from gestor_tareas.aplicacion.tarea.cambiar_vencimiento import CambiarVencimiento
from gestor_tareas.aplicacion.tarea.crear_tarea import CrearTarea
from gestor_tareas.aplicacion.tarea.desvincular_tarea import DesvincularTarea
from gestor_tareas.aplicacion.tarea.editar_subtarea import EditarSubtarea
from gestor_tareas.aplicacion.tarea.eliminar_subtarea import EliminarSubtarea
from gestor_tareas.aplicacion.tarea.eliminar_tarea import EliminarTarea
from gestor_tareas.aplicacion.tarea.hibernar_tarea import HibernarTarea
from gestor_tareas.aplicacion.tarea.listar_tareas import ListarTareas
from gestor_tareas.aplicacion.tarea.marcar_completada import MarcarCompletada
from gestor_tareas.aplicacion.tarea.marcar_subtarea_resuelta import MarcarSubtareaResuelta
from gestor_tareas.aplicacion.tarea.reanudar_tarea import ReanudarTarea
from gestor_tareas.aplicacion.tarea.vincular_tareas import VincularTareas
from gestor_tareas.dominio.excepciones import (
    AsignacionDeEstadoInvalidaError,
    AsignacionDeWorkflowInvalidaError,
)
from gestor_tareas.dominio.tarea.entidades import Oportunidad, Tarea
from gestor_tareas.dominio.tarea.vinculos import VinculoInvalidoError
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_foco_sqlalchemy import (
    RepositorioFocoSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_grupos_estados_sqlalchemy import (  # noqa: E501
    RepositorioGruposEstadosSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_tareas_sqlalchemy import (
    RepositorioTareasSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_workflows_sqlalchemy import (  # noqa: E501
    RepositorioWorkflowsSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorios_catalogos_sqlalchemy import (  # noqa: E501
    RepositorioEtiquetasSqlAlchemy,
    RepositorioPersonasSqlAlchemy,
    RepositorioSubestadosSqlAlchemy,
)
from gestor_tareas.interfaces.api.dependencias import obtener_sesion
from gestor_tareas.interfaces.api.respuestas_error import (
    RESPUESTA_CUERPO_MALFORMADO,
    RESPUESTA_NO_ENCONTRADO,
)
from gestor_tareas.interfaces.api.v1.esquemas.grupo_estados import TareaEstadoEsquema
from gestor_tareas.interfaces.api.v1.esquemas.tarea import (
    SubtareaCrearEsquema,
    SubtareaEditarEsquema,
    SubtareaResueltaEsquema,
    TareaActualizarEsquema,
    TareaCompletadaEsquema,
    TareaCrearEsquema,
    TareaHibernarEsquema,
    TareaSalidaEsquema,
    TareaSubestadoEsquema,
    TareaVencimientoEsquema,
    TareaVincularEsquema,
)

enrutador = APIRouter(prefix="/tareas", tags=["Tareas"])

RESPUESTA_ESTADO_DE_HIBERNACION = {
    409: {"description": "La tarea ya está hibernada (al hibernar) o no lo está (al reanudar)"}
}


def _a_esquema(tarea: Tarea) -> TareaSalidaEsquema:
    return TareaSalidaEsquema(**asdict(tarea))


def _argumentos(datos: TareaCrearEsquema) -> dict:
    """Datos del cuerpo para el caso de uso, con la oportunidad como entidad. Si el
    cuerpo no trae ``subestado``, no se pasa: en la edición, la tarea lo conserva."""
    argumentos = datos.model_dump(exclude={"oportunidad"})
    if "subestado" not in datos.model_fields_set:
        del argumentos["subestado"]
    if datos.oportunidad is not None:
        argumentos["oportunidad"] = Oportunidad(**datos.oportunidad.model_dump())
    return argumentos


def _error_de_validacion(campo: str, valor: object, error: Exception) -> RequestValidationError:
    return RequestValidationError(
        [{"type": "value_error", "loc": ("body", campo), "msg": str(error), "input": valor}]
    )


def _validando_estado(campo: str, valor: object, operacion: Callable[[], Tarea]) -> Tarea:
    """Ejecuta la operación y publica un grupo o un estado que la tarea no admite como
    un error de validación del campo del cuerpo (422), con el mismo formato que el
    resto, que es el que publica el contrato."""
    try:
        return operacion()
    except AsignacionDeEstadoInvalidaError as error:
        raise _error_de_validacion(campo, valor, error) from error


def _validando_grupo_y_workflow(datos: TareaCrearEsquema, operacion: Callable[[], Tarea]) -> Tarea:
    """Como ``_validando_estado`` para el grupo de estados, y un workflow que no existe
    como error de validación de ``workflow_id`` (422)."""
    try:
        return _validando_estado("grupo_estados_id", datos.grupo_estados_id, operacion)
    except AsignacionDeWorkflowInvalidaError as error:
        raise _error_de_validacion("workflow_id", datos.workflow_id, error) from error


@enrutador.get("", response_model=list[TareaSalidaEsquema])
def listar(sesion: Session = Depends(obtener_sesion)) -> list[TareaSalidaEsquema]:
    """Devuelve todas las tareas ordenadas por id ascendente."""
    tareas = ListarTareas(RepositorioTareasSqlAlchemy(sesion)).ejecutar()
    return [_a_esquema(t) for t in tareas]


@enrutador.post(
    "",
    response_model=TareaSalidaEsquema,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPUESTA_CUERPO_MALFORMADO},
)
def crear(
    datos: TareaCrearEsquema, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Crea una tarea pendiente con nombre, prioridad opcional (1–5), descripción, fecha de
    creación, fecha de vencimiento opcional (no anterior a la de creación; si lo es, 422),
    etiquetas, personas asignadas y tipo opcional. Con tipo "oportunidad", los
    datos de `oportunidad` son obligatorios; sin tipo, deben ser null (422).

    Las etiquetas y personas se buscan en su catálogo sin distinguir mayúsculas
    (se conserva la grafía guardada) y se dan de alta si no existen.

    Con `workflow_id`, la tarea recibe en `subtareas` una subtarea por cada paso
    vigente del workflow, en su orden, pendiente y sin persona ni prioridad; son
    subtareas como cualquier otra (renombrar o añadir pasos después no las altera),
    pero se muestran en el orden actual de los pasos del workflow de la tarea. 422
    si el workflow no existe. El tipo de la tarea no le añade subtareas.

    Con `grupo_estados_id`, la tarea queda en el primer estado del grupo; 422 si el
    grupo no existe o no tiene estados. Sin él, no tiene grupo ni estado.

    `subestado` (opcional, como mucho uno) se busca en el catálogo de subestados como
    las etiquetas y se da de alta si no existe; sin él (o null), no tiene subestado.
    """
    caso_de_uso = CrearTarea(
        RepositorioTareasSqlAlchemy(sesion),
        RepositorioEtiquetasSqlAlchemy(sesion),
        RepositorioPersonasSqlAlchemy(sesion),
        RepositorioWorkflowsSqlAlchemy(sesion),
        RepositorioGruposEstadosSqlAlchemy(sesion),
        repositorio_subestados=RepositorioSubestadosSqlAlchemy(sesion),
    )
    tarea = _validando_grupo_y_workflow(datos, lambda: caso_de_uso.ejecutar(**_argumentos(datos)))
    return _a_esquema(tarea)


@enrutador.put(
    "/{id_tarea:int}",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def actualizar(
    id_tarea: int, datos: TareaActualizarEsquema, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Sustituye todos los datos de una tarea existente, incluidos sus conjuntos de
    etiquetas y personas asignadas, y su tipo con sus datos (sin tipo, se borran
    los datos de oportunidad); 404 si el id no existe y 422 si la fecha de
    vencimiento es anterior a la de creación o el tipo no casa con sus datos.
    El estado completada no cambia (solo lo cambia `PATCH .../completada`), ni las
    subtareas que ya tiene, tampoco al cambiar el tipo.

    `workflow_id` también se sustituye: con un workflow distinto del que tenía
    (también si no tenía ninguno), la tarea recibe una subtarea nueva por cada paso
    del workflow, en su orden, después de las que ya tiene; con el mismo workflow, o
    si falta o es null (la tarea queda sin workflow), sus subtareas no cambian. 422
    si el workflow no existe.

    `grupo_estados_id` también se sustituye: con el mismo grupo que ya tenía, la tarea
    conserva su estado; con otro, queda en su primer estado, y si falta o es null,
    queda sin grupo ni estado. 422 si el grupo no existe o no tiene estados.

    `subestado` es lo único que no se sustituye si falta: sin él, la tarea conserva
    su subestado; con un nombre, se busca o se da de alta en el catálogo como en el
    alta, y con null la tarea queda sin subestado."""
    caso_de_uso = ActualizarTarea(
        RepositorioTareasSqlAlchemy(sesion),
        RepositorioEtiquetasSqlAlchemy(sesion),
        RepositorioPersonasSqlAlchemy(sesion),
        RepositorioGruposEstadosSqlAlchemy(sesion),
        RepositorioWorkflowsSqlAlchemy(sesion),
        repositorio_subestados=RepositorioSubestadosSqlAlchemy(sesion),
    )
    tarea = _validando_grupo_y_workflow(
        datos, lambda: caso_de_uso.ejecutar(id_tarea, **_argumentos(datos))
    )
    return _a_esquema(tarea)


@enrutador.patch(
    "/{id_tarea:int}/completada",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def marcar_completada(
    id_tarea: int, datos: TareaCompletadaEsquema, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Marca la tarea como completada (`true`) o la deja pendiente (`false`) y la
    devuelve con el resto de sus datos sin cambios; 404 si el id no existe y 422
    si `completada` no es un booleano de JSON."""
    tarea = MarcarCompletada(RepositorioTareasSqlAlchemy(sesion)).ejecutar(
        id_tarea, datos.completada
    )
    return _a_esquema(tarea)


@enrutador.patch(
    "/{id_tarea:int}/vencimiento",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def cambiar_vencimiento(
    id_tarea: int, datos: TareaVencimientoEsquema, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Cambia solo la fecha de vencimiento de la tarea (lo usa el calendario al
    arrastrarla a otro día) y la devuelve con el resto de sus datos sin cambios; 404
    si el id no existe y 422 si la fecha falta, no tiene el formato o es anterior a la
    de creación."""
    tarea = CambiarVencimiento(RepositorioTareasSqlAlchemy(sesion)).ejecutar(
        id_tarea, datos.fecha_vencimiento
    )
    return _a_esquema(tarea)


@enrutador.post(
    "/{id_tarea:int}/hibernar",
    response_model=TareaSalidaEsquema,
    responses={
        **RESPUESTA_NO_ENCONTRADO,
        **RESPUESTA_ESTADO_DE_HIBERNACION,
        **RESPUESTA_CUERPO_MALFORMADO,
    },
)
def hibernar(
    id_tarea: int,
    datos: TareaHibernarEsquema | None = None,
    sesion: Session = Depends(obtener_sesion),
) -> TareaSalidaEsquema:
    """Hiberna la tarea: su contador de vencimiento deja de correr desde este instante,
    que el servidor pone en `hibernada_desde` (UTC), y la devuelve con el resto de sus
    datos sin cambios. Si el cuerpo trae `comentario`, se añade al histórico de la
    tarea como un comentario normal, con ese mismo instante y en la misma operación
    (null, sin indicar o sin cuerpo: ninguno). 404 si el id no existe, 409 si ya está
    hibernada y 422 si el comentario no cumple las reglas del alta de un comentario."""
    comentario = datos.comentario if datos is not None else None
    tarea = HibernarTarea(RepositorioTareasSqlAlchemy(sesion)).ejecutar(id_tarea, comentario)
    return _a_esquema(tarea)


@enrutador.post(
    "/{id_tarea:int}/reanudar",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_ESTADO_DE_HIBERNACION},
)
def reanudar(id_tarea: int, sesion: Session = Depends(obtener_sesion)) -> TareaSalidaEsquema:
    """Reanuda la tarea hibernada y la devuelve: su `fecha_vencimiento` (si tiene) se
    corre exactamente el tiempo que ha estado hibernada, así que le queda el mismo
    tiempo que al hibernarla, y `hibernada_desde` vuelve a null. La `fecha_vencimiento`
    de cada subtarea (si tiene) se corre lo mismo. El resto de sus datos no cambia.
    404 si el id no existe y 409 si no está hibernada."""
    tarea = ReanudarTarea(RepositorioTareasSqlAlchemy(sesion)).ejecutar(id_tarea)
    return _a_esquema(tarea)


@enrutador.post(
    "/{id_tarea:int}/vinculadas",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def vincular(
    id_tarea: int, datos: TareaVincularEsquema, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Vincula la tarea con las tareas de `ids`, en los dos sentidos (cada una muestra
    a la otra en `vinculadas`), y la devuelve con el resto de sus datos sin cambios.
    Los ids ya vinculados o repetidos se ignoran. 404 si la tarea o alguno de los ids
    no existe (sin vincular ninguno) y 422 si `ids` está vacío o incluye la propia
    tarea."""
    try:
        tarea = VincularTareas(RepositorioTareasSqlAlchemy(sesion)).ejecutar(id_tarea, datos.ids)
    except VinculoInvalidoError as error:
        raise _error_de_validacion("ids", datos.ids, error) from error
    return _a_esquema(tarea)


@enrutador.delete(
    "/{id_tarea:int}/vinculadas/{id_vinculada:int}",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def desvincular(
    id_tarea: int, id_vinculada: int, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Quita el vínculo entre las dos tareas, en los dos sentidos, y devuelve la tarea
    `id_tarea`. Si no estaban vinculadas, la devuelve sin cambios. 404 si alguna de
    las dos no existe."""
    tarea = DesvincularTarea(RepositorioTareasSqlAlchemy(sesion)).ejecutar(id_tarea, id_vinculada)
    return _a_esquema(tarea)


@enrutador.patch(
    "/{id_tarea:int}/estado",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def cambiar_estado(
    id_tarea: int, datos: TareaEstadoEsquema, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Mueve la tarea al estado `estado_id` de su grupo de estados (cualquiera, sin
    seguir un orden) y la devuelve con el resto de sus datos sin cambios. 404 si la
    tarea no existe; 422 si no tiene grupo, si el estado no es de su grupo o si
    `estado_id` no es un entero."""
    caso_de_uso = CambiarEstadoTarea(
        RepositorioTareasSqlAlchemy(sesion), RepositorioGruposEstadosSqlAlchemy(sesion)
    )
    tarea = _validando_estado(
        "estado_id", datos.estado_id, lambda: caso_de_uso.ejecutar(id_tarea, datos.estado_id)
    )
    return _a_esquema(tarea)


@enrutador.patch(
    "/{id_tarea:int}/subestado",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def cambiar_subestado(
    id_tarea: int, datos: TareaSubestadoEsquema, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Cambia solo el subestado de la tarea y la devuelve con el resto de sus datos sin
    cambios. Con un nombre, se busca en el catálogo de subestados como en el alta y se
    da de alta si no existe; con null, la tarea queda sin subestado. 404 si la tarea no
    existe; 422 si falta `subestado` o no es un nombre válido."""
    tarea = CambiarSubestadoTarea(
        RepositorioTareasSqlAlchemy(sesion), RepositorioSubestadosSqlAlchemy(sesion)
    ).ejecutar(id_tarea, datos.subestado)
    return _a_esquema(tarea)


@enrutador.delete(
    "/{id_tarea:int}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def eliminar(id_tarea: int, sesion: Session = Depends(obtener_sesion)) -> Response:
    """Borra la tarea con sus datos de tipo, sus subtareas, sus comentarios y los de
    sus subtareas. Las etiquetas y personas del catálogo se conservan. 404 si la
    tarea no existe. Si la tarea (o una subtarea suya) estaba en foco, quita el foco
    y cierra su periodo del historial."""
    EliminarTarea(RepositorioTareasSqlAlchemy(sesion), RepositorioFocoSqlAlchemy(sesion)).ejecutar(
        id_tarea
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@enrutador.post(
    "/{id_tarea:int}/subtareas",
    response_model=TareaSalidaEsquema,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def anadir_subtarea(
    id_tarea: int, datos: SubtareaCrearEsquema, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Añade una subtarea pendiente al final de las de la tarea y devuelve la tarea
    completa. El nombre es obligatorio (1–200 caracteres tras recortar); la persona
    asignada (1–100), la prioridad (1–5) y la fecha de vencimiento (hora local, sin
    validarla contra las fechas de la tarea) son opcionales. La persona se busca en su
    catálogo sin distinguir mayúsculas (se conserva la grafía guardada) y se da de
    alta si no existe. 404 si la tarea no existe."""
    tarea = AnadirSubtarea(
        RepositorioTareasSqlAlchemy(sesion), RepositorioPersonasSqlAlchemy(sesion)
    ).ejecutar(id_tarea, **datos.model_dump())
    return _a_esquema(tarea)


@enrutador.patch(
    "/{id_tarea:int}/subtareas/{id_subtarea:int}/resuelta",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def marcar_subtarea_resuelta(
    id_tarea: int,
    id_subtarea: int,
    datos: SubtareaResueltaEsquema,
    sesion: Session = Depends(obtener_sesion),
) -> TareaSalidaEsquema:
    """Marca la subtarea como resuelta (`true`) o la reabre (`false`) y devuelve la
    tarea con el resto de sus datos sin cambios; 404 si la tarea no existe o no
    tiene una subtarea con ese id (también si la subtarea es de otra tarea) y 422
    si `resuelta` no es un booleano de JSON."""
    tarea = MarcarSubtareaResuelta(RepositorioTareasSqlAlchemy(sesion)).ejecutar(
        id_tarea, id_subtarea, datos.resuelta
    )
    return _a_esquema(tarea)


@enrutador.put(
    "/{id_tarea:int}/subtareas/{id_subtarea:int}",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def editar_subtarea(
    id_tarea: int,
    id_subtarea: int,
    datos: SubtareaEditarEsquema,
    sesion: Session = Depends(obtener_sesion),
) -> TareaSalidaEsquema:
    """Sustituye el nombre, la persona asignada, la prioridad y la fecha de vencimiento
    de la subtarea y devuelve la tarea completa. Las validaciones son las del alta. Es
    un reemplazo completo: si `asignado`, `prioridad` o `fecha_vencimiento` faltan o
    son `null`, se vacían; el estado
    resuelta no cambia. La persona se busca en su catálogo sin distinguir mayúsculas
    y se da de alta si no existe. 404 si la tarea no existe o no tiene una subtarea
    con ese id (también si la subtarea es de otra tarea); entonces no se da de alta
    a nadie."""
    tarea = EditarSubtarea(
        RepositorioTareasSqlAlchemy(sesion), RepositorioPersonasSqlAlchemy(sesion)
    ).ejecutar(id_tarea, id_subtarea, **datos.model_dump())
    return _a_esquema(tarea)


@enrutador.delete(
    "/{id_tarea:int}/subtareas/{id_subtarea:int}",
    response_model=TareaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def eliminar_subtarea(
    id_tarea: int, id_subtarea: int, sesion: Session = Depends(obtener_sesion)
) -> TareaSalidaEsquema:
    """Borra la subtarea con sus comentarios y devuelve la tarea con el resto de sus
    datos sin cambios; 404 si la tarea no existe o no tiene una subtarea con ese id
    (también si la subtarea es de otra tarea). Si la subtarea estaba en foco, quita el
    foco y cierra su periodo del historial."""
    tarea = EliminarSubtarea(
        RepositorioTareasSqlAlchemy(sesion), RepositorioFocoSqlAlchemy(sesion)
    ).ejecutar(id_tarea, id_subtarea)
    return _a_esquema(tarea)
