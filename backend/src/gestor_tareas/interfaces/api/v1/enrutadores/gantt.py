from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from gestor_tareas.aplicacion.gantt.casos_uso import (
    ActualizarDiagrama,
    CrearDiagrama,
    EliminarDiagrama,
    ListarDiagramas,
    ObtenerDiagrama,
    ReemplazarContenidoDiagrama,
)
from gestor_tareas.dominio.gantt.entidades import DiagramaGantt, ResumenDiagramaGantt
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_diagramas_gantt_sqlalchemy import (  # noqa: E501
    RepositorioDiagramasGanttSqlAlchemy,
)
from gestor_tareas.interfaces.api.dependencias import obtener_sesion
from gestor_tareas.interfaces.api.respuestas_error import (
    RESPUESTA_CONFLICTO,
    RESPUESTA_CUERPO_MALFORMADO,
    RESPUESTA_NO_ENCONTRADO,
)
from gestor_tareas.interfaces.api.v1.esquemas.gantt import (
    ColoresGanttEsquema,
    ContenidoGanttEsquema,
    DiagramaEsquema,
    DiagramaResumenEsquema,
    DiagramaSalidaEsquema,
    EnlaceGanttSalidaEsquema,
    TareaGanttSalidaEsquema,
)

enrutador = APIRouter(prefix="/gantt", tags=["Gantt"])


def _a_resumen(diagrama: ResumenDiagramaGantt) -> DiagramaResumenEsquema:
    return DiagramaResumenEsquema(
        id=diagrama.id,
        nombre=diagrama.nombre,
        descripcion=diagrama.descripcion,
        num_tareas=diagrama.num_tareas,
        inicio=diagrama.inicio,
        fin=diagrama.fin,
        actualizado=diagrama.actualizado,
    )


def _a_esquema(diagrama: DiagramaGantt) -> DiagramaSalidaEsquema:
    return DiagramaSalidaEsquema(
        id=diagrama.id,
        nombre=diagrama.nombre,
        descripcion=diagrama.descripcion,
        actualizado=diagrama.actualizado,
        colores=ColoresGanttEsquema(
            tarea=diagrama.colores.tarea,
            subtarea=diagrama.colores.subtarea,
            resumen=diagrama.colores.resumen,
            hito=diagrama.colores.hito,
        ),
        tareas=[
            TareaGanttSalidaEsquema(
                id=t.id,
                texto=t.texto,
                inicio=t.inicio,
                fin=t.fin,
                progreso=t.progreso,
                tipo=t.tipo,
                padre=t.padre,
            )
            for t in diagrama.tareas
        ],
        enlaces=[
            EnlaceGanttSalidaEsquema(
                id=e.id,
                origen=e.origen,
                destino=e.destino,
                tipo=e.tipo,
            )
            for e in diagrama.enlaces
        ],
    )


def _repositorio(sesion: Session) -> RepositorioDiagramasGanttSqlAlchemy:
    return RepositorioDiagramasGanttSqlAlchemy(sesion)


@enrutador.get("", response_model=list[DiagramaResumenEsquema])
def listar(sesion: Session = Depends(obtener_sesion)) -> list[DiagramaResumenEsquema]:
    """Devuelve los diagramas ordenados por nombre, sin distinguir mayúsculas ni acentos,
    con su número de tareas, la fecha mínima de inicio y máxima de fin de sus tareas
    (null si no tiene) y la fecha y hora de su última modificación."""
    return [_a_resumen(d) for d in ListarDiagramas(_repositorio(sesion)).ejecutar()]


@enrutador.post(
    "",
    response_model=DiagramaSalidaEsquema,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def crear(
    datos: DiagramaEsquema, sesion: Session = Depends(obtener_sesion)
) -> DiagramaSalidaEsquema:
    """Da de alta un diagrama sin tareas. El nombre se recorta y tiene de 1 a 200
    caracteres y la descripción hasta 1000 (422); no puede haber otro con el mismo
    nombre sin distinguir mayúsculas (409)."""
    diagrama = CrearDiagrama(_repositorio(sesion)).ejecutar(datos.nombre, datos.descripcion)
    return _a_esquema(diagrama)


@enrutador.get(
    "/{id_diagrama:int}",
    response_model=DiagramaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def obtener(id_diagrama: int, sesion: Session = Depends(obtener_sesion)) -> DiagramaSalidaEsquema:
    """Devuelve el diagrama con sus tareas (en su orden guardado) y sus enlaces. 404 si
    no existe."""
    return _a_esquema(ObtenerDiagrama(_repositorio(sesion)).ejecutar(id_diagrama))


@enrutador.put(
    "/{id_diagrama:int}",
    response_model=DiagramaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def actualizar(
    id_diagrama: int, datos: DiagramaEsquema, sesion: Session = Depends(obtener_sesion)
) -> DiagramaSalidaEsquema:
    """Cambia el nombre y la descripción del diagrama (mismas reglas que en el alta). 404
    si no existe."""
    diagrama = ActualizarDiagrama(_repositorio(sesion)).ejecutar(
        id_diagrama, datos.nombre, datos.descripcion
    )
    return _a_esquema(diagrama)


@enrutador.delete(
    "/{id_diagrama:int}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def eliminar(id_diagrama: int, sesion: Session = Depends(obtener_sesion)) -> Response:
    """Elimina el diagrama con sus tareas y enlaces. 404 si no existe."""
    EliminarDiagrama(_repositorio(sesion)).ejecutar(id_diagrama)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@enrutador.put(
    "/{id_diagrama:int}/contenido",
    response_model=DiagramaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def reemplazar_contenido(
    id_diagrama: int, datos: ContenidoGanttEsquema, sesion: Session = Depends(obtener_sesion)
) -> DiagramaSalidaEsquema:
    """Reemplaza todas las tareas y enlaces del diagrama en una transacción y lo devuelve
    con los ids nuevos. Si trae ``colores`` ("#rrggbb" para tareas, subtareas, tareas
    resumen e hitos; 422 si no lo son) también los cambia; si no, se conservan. 422 (sin
    guardar nada) si las claves se repiten, una tarea termina antes de empezar, un hito
    dura más de un día, un padre o un enlace apunta a una clave que no está en la
    petición, hay ciclos de padres, un enlace une una tarea consigo misma o hay enlaces
    repetidos. 404 si el diagrama no existe."""
    diagrama = ReemplazarContenidoDiagrama(_repositorio(sesion)).ejecutar(
        id_diagrama, datos.a_dominio()
    )
    return _a_esquema(diagrama)
