from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from gestor_tareas.aplicacion.cpo.casos_uso import ListarConsumosDePersona, ListarCposDePersona
from gestor_tareas.aplicacion.persona.casos_uso import (
    CrearPersona,
    EliminarPersona,
    RenombrarPersona,
)
from gestor_tareas.aplicacion.persona.listar_personas import ListarPersonas
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_cpos_sqlalchemy import (
    RepositorioCposSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorios_catalogos_sqlalchemy import (  # noqa: E501
    RepositorioPersonasSqlAlchemy,
)
from gestor_tareas.interfaces.api.dependencias import obtener_sesion
from gestor_tareas.interfaces.api.respuestas_error import (
    RESPUESTA_CONFLICTO,
    RESPUESTA_CUERPO_MALFORMADO,
    RESPUESTA_NO_ENCONTRADO,
)
from gestor_tareas.interfaces.api.v1.enrutadores.conversion_cpos import (
    consumo_de_persona_a_esquema,
    cpo_de_persona_a_esquema,
    persona_a_esquema,
)
from gestor_tareas.interfaces.api.v1.esquemas.catalogos import (
    PersonaEsquema,
    PersonaSalidaEsquema,
)
from gestor_tareas.interfaces.api.v1.esquemas.cpo import (
    ConsumoDePersonaSalidaEsquema,
    CpoDePersonaEsquema,
)

enrutador = APIRouter(prefix="/personas", tags=["Personas"])


@enrutador.get("", response_model=list[PersonaSalidaEsquema])
def listar(sesion: Session = Depends(obtener_sesion)) -> list[PersonaSalidaEsquema]:
    """Devuelve el catálogo de personas ordenado por nombre sin distinguir mayúsculas."""
    personas = ListarPersonas(RepositorioPersonasSqlAlchemy(sesion)).ejecutar()
    return [PersonaSalidaEsquema(id=p.id, nombre=p.nombre) for p in personas]


@enrutador.post(
    "",
    response_model=PersonaSalidaEsquema,
    status_code=status.HTTP_201_CREATED,
    responses={**RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def crear(datos: PersonaEsquema, sesion: Session = Depends(obtener_sesion)) -> PersonaSalidaEsquema:
    """Da de alta una persona (nombre y dos apellidos en un solo campo). El nombre se
    recorta y tiene de 1 a 100 caracteres (422); es único sin distinguir mayúsculas
    (409)."""
    persona = CrearPersona(RepositorioPersonasSqlAlchemy(sesion)).ejecutar(datos.nombre)
    return persona_a_esquema(persona)


@enrutador.put(
    "/{id_persona:int}",
    response_model=PersonaSalidaEsquema,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO, **RESPUESTA_CUERPO_MALFORMADO},
)
def renombrar(
    id_persona: int, datos: PersonaEsquema, sesion: Session = Depends(obtener_sesion)
) -> PersonaSalidaEsquema:
    """Cambia el nombre de la persona (mismas reglas que en el alta). 404 si no existe."""
    persona = RenombrarPersona(RepositorioPersonasSqlAlchemy(sesion)).ejecutar(
        id_persona, datos.nombre
    )
    return persona_a_esquema(persona)


@enrutador.delete(
    "/{id_persona:int}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={**RESPUESTA_NO_ENCONTRADO, **RESPUESTA_CONFLICTO},
)
def eliminar(id_persona: int, sesion: Session = Depends(obtener_sesion)) -> Response:
    """Elimina la persona. 404 si no existe; 409 si está en uso (tareas, servicios, CPOs
    o consumos)."""
    EliminarPersona(RepositorioPersonasSqlAlchemy(sesion)).ejecutar(id_persona)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@enrutador.get(
    "/{id_persona:int}/consumos",
    response_model=list[ConsumoDePersonaSalidaEsquema],
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def consumos(
    id_persona: int, sesion: Session = Depends(obtener_sesion)
) -> list[ConsumoDePersonaSalidaEsquema]:
    """Histórico de consumo de la persona: sus consumos de CPO (con las horas que le
    quedan a la CPO al final de ese mes, contando a todas sus personas) y sus horas
    pendientes de CPO (`pendiente: true`, `cpo: null`). Por mes descendente; dentro del
    mes, los de CPO por código y al final los pendientes. 404 si la persona no existe."""
    historico = ListarConsumosDePersona(RepositorioCposSqlAlchemy(sesion)).ejecutar(id_persona)
    return [consumo_de_persona_a_esquema(c) for c in historico]


@enrutador.get(
    "/{id_persona:int}/cpos",
    response_model=list[CpoDePersonaEsquema],
    responses={**RESPUESTA_NO_ENCONTRADO},
)
def cpos(id_persona: int, sesion: Session = Depends(obtener_sesion)) -> list[CpoDePersonaEsquema]:
    """CPOs en las que está la persona (resumen con las horas que ha consumido ella),
    ordenadas por servicio (cliente y nombre) y código. 404 si la persona no existe."""
    lista = ListarCposDePersona(RepositorioCposSqlAlchemy(sesion)).ejecutar(id_persona)
    return [cpo_de_persona_a_esquema(c, id_persona) for c in lista]
