from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from gestor_tareas.aplicacion.cpo.casos_uso import (
    ActualizarCpo,
    AnadirConsumo,
    CambiarConsumo,
    CrearCpo,
    EliminarConsumo,
    EliminarCpo,
    ListarCpos,
    ObtenerCpo,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_cpos_sqlalchemy import (
    RepositorioCposSqlAlchemy,
)
from gestor_tareas.interfaces.api.dependencias import obtener_sesion
from gestor_tareas.interfaces.api.respuestas_error import (
    RESPUESTA_CONFLICTO,
    RESPUESTA_CUERPO_MALFORMADO,
    RESPUESTA_NO_ENCONTRADO,
)
from gestor_tareas.interfaces.api.v1.enrutadores.conversion_cpos import (
    cpo_a_detalle,
    cpo_a_resumen,
)
from gestor_tareas.interfaces.api.v1.esquemas.cpo import (
    ConsumoActualizarEsquema,
    ConsumoCrearEsquema,
    CpoActualizarEsquema,
    CpoCrearEsquema,
    CpoDetalleEsquema,
    CpoResumenEsquema,
)

enrutador = APIRouter(prefix="/cpos", tags=["CPOs"])


def _repositorio(sesion: Session) -> RepositorioCposSqlAlchemy:
    return RepositorioCposSqlAlchemy(sesion)


@enrutador.get("", response_model=list[CpoResumenEsquema])
def listar(sesion: Session = Depends(obtener_sesion)) -> list[CpoResumenEsquema]:
    """Devuelve todas las CPOs (resumen) ordenadas por servicio (cliente y nombre) y
    después por código, sin distinguir mayúsculas ni acentos."""
    return [cpo_a_resumen(c) for c in ListarCpos(_repositorio(sesion)).ejecutar()]


@enrutador.post(
    "",
    response_model=CpoDetalleEsquema,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def crear(datos: CpoCrearEsquema, sesion: Session = Depends(obtener_sesion)) -> CpoDetalleEsquema:
    """Da de alta una CPO. El código se recorta, tiene de 1 a 50 caracteres y es único
    sin distinguir mayúsculas (409); las horas son > 0, con como mucho 2 decimales y
    hasta 99999.99. Necesita al menos una persona y todas deben estar asociadas al
    servicio (422). 404 si el servicio o alguna persona no existe. Datos económicos
    opcionales: descripción (hasta 500) y observaciones (hasta 2000), recortadas y null
    si quedan vacías; tarifa en €/h (> 0, hasta 9999.99, o null) y facturado en € (≥ 0,
    hasta 99999999.99, 0 por defecto), con como mucho 2 decimales. El importe es horas ×
    tarifa y el pendiente de facturar, importe - facturado (null sin tarifa)."""
    cpo = CrearCpo(_repositorio(sesion)).ejecutar(
        datos.codigo, datos.horas, datos.servicio_id, datos.personas, datos.economicos()
    )
    return cpo_a_detalle(cpo)


@enrutador.get(
    "/{id_cpo:int}", response_model=CpoDetalleEsquema, responses={**RESPUESTA_NO_ENCONTRADO}
)
def obtener(id_cpo: int, sesion: Session = Depends(obtener_sesion)) -> CpoDetalleEsquema:
    """Devuelve la CPO con sus consumos (por mes descendente y persona). 404 si no
    existe."""
    return cpo_a_detalle(ObtenerCpo(_repositorio(sesion)).ejecutar(id_cpo))


@enrutador.put(
    "/{id_cpo:int}",
    response_model=CpoDetalleEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def actualizar(
    id_cpo: int, datos: CpoActualizarEsquema, sesion: Session = Depends(obtener_sesion)
) -> CpoDetalleEsquema:
    """Cambia el código, las horas, las personas y los datos económicos (mismas reglas
    que en el alta); el servicio no cambia. Es un reemplazo completo: los datos
    económicos que no vienen vuelven a su valor por defecto. 409 si se quita a una
    persona con consumos en la CPO."""
    cpo = ActualizarCpo(_repositorio(sesion)).ejecutar(
        id_cpo, datos.codigo, datos.horas, datos.personas, datos.economicos()
    )
    return cpo_a_detalle(cpo)


@enrutador.delete(
    "/{id_cpo:int}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def eliminar(id_cpo: int, sesion: Session = Depends(obtener_sesion)) -> Response:
    """Elimina la CPO con sus consumos. 404 si no existe."""
    EliminarCpo(_repositorio(sesion)).ejecutar(id_cpo)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@enrutador.post(
    "/{id_cpo:int}/consumos",
    response_model=CpoDetalleEsquema,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def anadir_consumo(
    id_cpo: int, datos: ConsumoCrearEsquema, sesion: Session = Depends(obtener_sesion)
) -> CpoDetalleEsquema:
    """Registra las horas que una persona de la CPO consume en un mes (`YYYY-MM`): > 0,
    con como mucho 2 decimales y hasta 9999.99. Superar las horas de la CPO se permite y
    la marca como excedida. 422 si la persona no está en la CPO; 409 si ya hay un
    consumo de esa persona en ese mes para la CPO."""
    cpo = AnadirConsumo(_repositorio(sesion)).ejecutar(
        id_cpo, datos.persona_id, datos.mes, datos.horas
    )
    return cpo_a_detalle(cpo)


@enrutador.put(
    "/{id_cpo:int}/consumos/{id_consumo:int}",
    response_model=CpoDetalleEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CUERPO_MALFORMADO},
)
def cambiar_consumo(
    id_cpo: int,
    id_consumo: int,
    datos: ConsumoActualizarEsquema,
    sesion: Session = Depends(obtener_sesion),
) -> CpoDetalleEsquema:
    """Cambia las horas del consumo. 404 si la CPO no existe o el consumo no es suyo."""
    cpo = CambiarConsumo(_repositorio(sesion)).ejecutar(id_cpo, id_consumo, datos.horas)
    return cpo_a_detalle(cpo)


@enrutador.delete(
    "/{id_cpo:int}/consumos/{id_consumo:int}",
    response_model=CpoDetalleEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def eliminar_consumo(
    id_cpo: int, id_consumo: int, sesion: Session = Depends(obtener_sesion)
) -> CpoDetalleEsquema:
    """Elimina el consumo y devuelve la CPO. 404 si la CPO no existe o el consumo no es
    suyo."""
    return cpo_a_detalle(EliminarConsumo(_repositorio(sesion)).ejecutar(id_cpo, id_consumo))
