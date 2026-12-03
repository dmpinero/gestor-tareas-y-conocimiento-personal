"""Horas «Pdte CPO» de cada servicio: consumos de sus personas que aún no tienen CPO y
que después se asignan a una CPO del servicio."""

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from gestor_tareas.aplicacion.cpo.consumos_pendientes import (
    AsignarConsumoPendiente,
    CambiarConsumoPendiente,
    CrearConsumoPendiente,
    EliminarConsumoPendiente,
    ListarConsumosPendientes,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_consumos_pendientes_sqlalchemy import (  # noqa: E501
    RepositorioConsumosPendientesSqlAlchemy,
)
from gestor_tareas.interfaces.api.dependencias import obtener_sesion
from gestor_tareas.interfaces.api.respuestas_error import (
    RESPUESTA_CONFLICTO,
    RESPUESTA_CUERPO_MALFORMADO,
    RESPUESTA_NO_ENCONTRADO,
)
from gestor_tareas.interfaces.api.v1.enrutadores.conversion_cpos import (
    consumo_pendiente_a_esquema,
    cpo_a_detalle,
)
from gestor_tareas.interfaces.api.v1.esquemas.cpo import (
    AsignarConsumoPendienteEsquema,
    ConsumoPendienteActualizarEsquema,
    ConsumoPendienteCrearEsquema,
    ConsumoPendienteSalidaEsquema,
    CpoDetalleEsquema,
)

enrutador = APIRouter(prefix="/servicios/{id_servicio:int}/consumos-pendientes", tags=["Servicios"])


def _repositorio(sesion: Session) -> RepositorioConsumosPendientesSqlAlchemy:
    return RepositorioConsumosPendientesSqlAlchemy(sesion)


@enrutador.get(
    "", response_model=list[ConsumoPendienteSalidaEsquema], responses={**RESPUESTA_NO_ENCONTRADO}
)
def listar(
    id_servicio: int, sesion: Session = Depends(obtener_sesion)
) -> list[ConsumoPendienteSalidaEsquema]:
    """Horas pendientes de CPO del servicio, por mes descendente y después por nombre de
    la persona. 404 si el servicio no existe."""
    pendientes = ListarConsumosPendientes(_repositorio(sesion)).ejecutar(id_servicio)
    return [consumo_pendiente_a_esquema(p) for p in pendientes]


@enrutador.post(
    "",
    response_model=ConsumoPendienteSalidaEsquema,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def crear(
    id_servicio: int, datos: ConsumoPendienteCrearEsquema, sesion: Session = Depends(obtener_sesion)
) -> ConsumoPendienteSalidaEsquema:
    """Registra las horas de un mes (`YYYY-MM`) de una persona del servicio que aún no
    tienen CPO: > 0, con como mucho 2 decimales y hasta 9999.99. 404 si el servicio no
    existe; 422 si la persona no está asociada al servicio (o no existe); 409 si ya hay
    horas pendientes de esa persona en ese mes."""
    pendiente = CrearConsumoPendiente(_repositorio(sesion)).ejecutar(
        id_servicio, datos.persona_id, datos.mes, datos.horas
    )
    return consumo_pendiente_a_esquema(pendiente)


@enrutador.put(
    "/{id_pendiente:int}",
    response_model=ConsumoPendienteSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def cambiar(
    id_servicio: int,
    id_pendiente: int,
    datos: ConsumoPendienteActualizarEsquema,
    sesion: Session = Depends(obtener_sesion),
) -> ConsumoPendienteSalidaEsquema:
    """Cambia las horas pendientes. 404 si no existen o son de otro servicio."""
    pendiente = CambiarConsumoPendiente(_repositorio(sesion)).ejecutar(
        id_servicio, id_pendiente, datos.horas
    )
    return consumo_pendiente_a_esquema(pendiente)


@enrutador.delete(
    "/{id_pendiente:int}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def eliminar(
    id_servicio: int, id_pendiente: int, sesion: Session = Depends(obtener_sesion)
) -> Response:
    """Elimina las horas pendientes. 404 si no existen o son de otro servicio."""
    EliminarConsumoPendiente(_repositorio(sesion)).ejecutar(id_servicio, id_pendiente)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@enrutador.post(
    "/{id_pendiente:int}/asignar",
    response_model=CpoDetalleEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def asignar(
    id_servicio: int,
    id_pendiente: int,
    datos: AsignarConsumoPendienteEsquema,
    sesion: Session = Depends(obtener_sesion),
) -> CpoDetalleEsquema:
    """Asigna las horas pendientes a una CPO del servicio: crea en ella el consumo (misma
    persona, mes y horas) y borra el pendiente, todo o nada; devuelve la CPO. 404 si el
    pendiente no existe o es de otro servicio, o si la CPO no existe o es de otro
    servicio; 422 si la persona no está en la CPO; 409 si la persona ya tiene un
    consumo en ese mes en la CPO (el pendiente se conserva)."""
    cpo = AsignarConsumoPendiente(_repositorio(sesion)).ejecutar(
        id_servicio, id_pendiente, datos.cpo_id
    )
    return cpo_a_detalle(cpo)
