from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from gestor_tareas.aplicacion.servicio.casos_uso import (
    ActualizarServicio,
    CrearServicio,
    EliminarServicio,
    ListarServicios,
    ObtenerServicio,
)
from gestor_tareas.dominio.servicio.entidades import Servicio
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_servicios_sqlalchemy import (  # noqa: E501
    RepositorioServiciosSqlAlchemy,
)
from gestor_tareas.interfaces.api.dependencias import obtener_sesion
from gestor_tareas.interfaces.api.respuestas_error import (
    RESPUESTA_CONFLICTO,
    RESPUESTA_CUERPO_MALFORMADO,
    RESPUESTA_NO_ENCONTRADO,
)
from gestor_tareas.interfaces.api.v1.esquemas.servicio import (
    ServicioEsquema,
    ServicioSalidaEsquema,
)

enrutador = APIRouter(prefix="/servicios", tags=["Servicios"])


def _a_esquema(servicio: Servicio) -> ServicioSalidaEsquema:
    return ServicioSalidaEsquema(id=servicio.id, cliente=servicio.cliente, nombre=servicio.nombre)


def _repositorio(sesion: Session) -> RepositorioServiciosSqlAlchemy:
    return RepositorioServiciosSqlAlchemy(sesion)


@enrutador.get("", response_model=list[ServicioSalidaEsquema])
def listar(sesion: Session = Depends(obtener_sesion)) -> list[ServicioSalidaEsquema]:
    """Devuelve los servicios ordenados por cliente y después por nombre, sin distinguir
    mayúsculas."""
    return [_a_esquema(s) for s in ListarServicios(_repositorio(sesion)).ejecutar()]


@enrutador.post(
    "",
    response_model=ServicioSalidaEsquema,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def crear(
    datos: ServicioEsquema, sesion: Session = Depends(obtener_sesion)
) -> ServicioSalidaEsquema:
    """Da de alta un servicio. Cliente y nombre se recortan y tienen de 1 a 200
    caracteres (422); no puede haber otro con el mismo cliente y nombre sin distinguir
    mayúsculas (409)."""
    servicio = CrearServicio(_repositorio(sesion)).ejecutar(datos.cliente, datos.nombre)
    return _a_esquema(servicio)


@enrutador.get(
    "/{id_servicio:int}",
    response_model=ServicioSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def obtener(id_servicio: int, sesion: Session = Depends(obtener_sesion)) -> ServicioSalidaEsquema:
    """Devuelve el servicio. 404 si no existe."""
    return _a_esquema(ObtenerServicio(_repositorio(sesion)).ejecutar(id_servicio))


@enrutador.put(
    "/{id_servicio:int}",
    response_model=ServicioSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def actualizar(
    id_servicio: int, datos: ServicioEsquema, sesion: Session = Depends(obtener_sesion)
) -> ServicioSalidaEsquema:
    """Cambia el cliente y el nombre del servicio (mismas reglas que en el alta). 404 si
    no existe."""
    servicio = ActualizarServicio(_repositorio(sesion)).ejecutar(
        id_servicio, datos.cliente, datos.nombre
    )
    return _a_esquema(servicio)


@enrutador.delete(
    "/{id_servicio:int}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def eliminar(id_servicio: int, sesion: Session = Depends(obtener_sesion)) -> Response:
    """Elimina el servicio. 404 si no existe."""
    EliminarServicio(_repositorio(sesion)).ejecutar(id_servicio)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
