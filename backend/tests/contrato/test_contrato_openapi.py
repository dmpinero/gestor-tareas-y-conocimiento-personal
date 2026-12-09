import re
from datetime import UTC, datetime
from decimal import Decimal

import schemathesis
from pydantic import ValidationError
from sqlalchemy import text

from gestor_tareas.dominio.conocimiento.entidades import PaginaNotion
from gestor_tareas.dominio.cpo.entidades import (
    FACTURADO_MAXIMO,
    HORAS_MAXIMAS_CONSUMO,
    HORAS_MAXIMAS_CPO,
    TARIFA_MAXIMA,
)
from gestor_tareas.dominio.excepciones import EntidadNoEncontradaError, NombreDuplicadoError
from gestor_tareas.dominio.grupo_estados.entidades import GrupoEstados
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_consumos_pendientes_sqlalchemy import (  # noqa: E501
    RepositorioConsumosPendientesSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_cpos_sqlalchemy import (
    RepositorioCposSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_diagramas_gantt_sqlalchemy import (  # noqa: E501
    RepositorioDiagramasGanttSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_grupos_estados_sqlalchemy import (  # noqa: E501
    RepositorioGruposEstadosSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_servicios_sqlalchemy import (  # noqa: E501
    RepositorioServiciosSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_siguientes_sqlalchemy import (  # noqa: E501
    RepositorioSiguientesSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_workflows_sqlalchemy import (  # noqa: E501
    RepositorioWorkflowsSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.repositorios.repositorios_catalogos_sqlalchemy import (  # noqa: E501
    RepositorioPersonasSqlAlchemy,
)
from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from gestor_tareas.interfaces.api.v1.enrutadores.conocimiento import (
    obtener_fuente_notion,
    obtener_modelo_lenguaje,
)
from gestor_tareas.interfaces.api.v1.esquemas.comentario import ComentarioCrearEsquema
from gestor_tareas.interfaces.api.v1.esquemas.tarea import PATRON_FECHA_HORA
from gestor_tareas.main import crear_aplicacion
from tests import imagenes_de_prueba
from tests.unitarios.aplicacion.dobles_conocimiento import FuenteNotionFalsa, ModeloLenguajeFalso


def _notion_del_contrato() -> FuenteNotionFalsa:
    pagina = PaginaNotion(
        "pagina-del-contrato",
        "Página del contrato",
        "https://n.so/contrato",
        datetime(2026, 11, 20, 9, 0, tzinfo=UTC),
    )
    return FuenteNotionFalsa(paginas=[pagina], textos={pagina.id: "Texto del contrato"})


# Conocimiento nunca sale a la red en el contrato: Notion y Claude son dobles, así que
# se prueban las respuestas 200 (y nunca el 503 sin credenciales, que sería un 5xx).
_aplicacion = crear_aplicacion()
_aplicacion.dependency_overrides[obtener_fuente_notion] = _notion_del_contrato
_aplicacion.dependency_overrides[obtener_modelo_lenguaje] = lambda: ModeloLenguajeFalso()
esquema = schemathesis.openapi.from_asgi("/openapi.json", _aplicacion)

# Cuando OpenAPI/JSON Schema no pueda expresar una restricción de negocio que
# sí se valida en Pydantic, añade aquí la ruta y el check a excluir, con un
# comentario que explique el motivo (ver el historial del proyecto de
# referencia para ejemplos). De momento no hay ninguna excepción.
_CHECKS_EXCLUIDOS_POR_RUTA: dict[str, list] = {}

_FECHA_HORA = re.compile(PATRON_FECHA_HORA)


def _a_fecha(valor: object) -> datetime | None:
    if isinstance(valor, str) and _FECHA_HORA.fullmatch(valor):
        return datetime.fromisoformat(valor).replace(microsecond=0)
    return None


def _respetar_orden_de_las_fechas(case: schemathesis.Case) -> None:
    """JSON Schema no puede comparar dos campos: que `fecha_vencimiento` no sea
    anterior a `fecha_creacion` (422) no figura en el contrato. En lugar de excluir
    `positive_data_acceptance` de toda la ruta, se corrige solo ese par de fechas
    en los cuerpos generados y el resto del cuerpo se sigue probando entero."""
    cuerpo = case.body
    if not isinstance(cuerpo, dict):
        return
    creacion = _a_fecha(cuerpo.get("fecha_creacion"))
    vencimiento = _a_fecha(cuerpo.get("fecha_vencimiento"))
    if creacion is not None and vencimiento is not None and vencimiento < creacion:
        cuerpo["fecha_vencimiento"] = cuerpo["fecha_creacion"]


def _fecha_de_creacion_de_la_tarea(id_tarea: object) -> datetime | None:
    if not isinstance(id_tarea, int):
        return None
    sesion = FabricaSesiones()
    try:
        return sesion.scalar(
            text("SELECT fecha_creacion FROM tareas WHERE id = :id"), {"id": id_tarea}
        )
    finally:
        sesion.close()


def _vencer_no_antes_de_la_creacion(case: schemathesis.Case) -> None:
    """`PATCH /tareas/{id}/vencimiento` responde 422 si la fecha es anterior a la de
    creación de la tarea guardada, algo que el contrato no puede expresar. Si la fecha
    generada es anterior, se envía la de creación (si la tarea no existe, el 404 es
    válido)."""
    if case.path != "/api/v1/tareas/{id_tarea}/vencimiento" or not _es_positivo_con_cuerpo(case):
        return
    vencimiento = _a_fecha(case.body.get("fecha_vencimiento"))
    if vencimiento is None:
        return
    creacion = _fecha_de_creacion_de_la_tarea((case.path_parameters or {}).get("id_tarea"))
    if creacion is not None and vencimiento < creacion:
        case.body["fecha_vencimiento"] = creacion.isoformat()


def _respetar_el_orden_del_rango_del_historial(case: schemathesis.Case) -> None:
    """Que `desde` sea anterior a `hasta` en `GET /foco/historial` (422 si no) no se
    puede expresar en JSON Schema: si el rango generado está al revés o vacío, se
    quita `hasta` y el resto de la consulta se sigue probando."""
    if case.path != "/api/v1/foco/historial" or not isinstance(case.query, dict):
        return
    try:
        desde = datetime.fromisoformat(str(case.query["desde"]))
        hasta = datetime.fromisoformat(str(case.query["hasta"]))
        invertido = desde >= hasta
    except (KeyError, ValueError, TypeError):
        return
    if invertido:
        del case.query["hasta"]


def _ids_de_los_pasos_actuales(id_workflow: object) -> list[int] | None:
    sesion = FabricaSesiones()
    try:
        workflows = RepositorioWorkflowsSqlAlchemy(sesion).listar()
    finally:
        sesion.close()
    workflow = next((w for w in workflows if w.id == id_workflow), None)
    return None if workflow is None else [p.id for p in workflow.pasos]


def _reordenar_los_pasos_que_existen(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que `ids` sea justo una permutación de los pasos
    guardados (si no, 422). En los casos que el contrato da por válidos se envían
    los ids actuales del workflow en orden inverso, para seguir probando la
    respuesta 200 (si el workflow no existe, el 404 es válido); los casos inválidos
    se envían tal cual."""
    if not (case.path == "/api/v1/workflows/{id_workflow}/orden" and _es_positivo_con_cuerpo(case)):
        return
    ids = _ids_de_los_pasos_actuales((case.path_parameters or {}).get("id_workflow"))
    if ids is not None:
        case.body["ids"] = ids[::-1]


def _reordenar_la_cola_que_existe(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que `entradas` sea justo la cola visible guardada
    (si no, 422). En los casos que el contrato da por válidos se envía la cola actual
    en orden inverso, para seguir probando la respuesta 200; los inválidos se envían
    tal cual."""
    if not (
        case.method == "PUT" and case.path == "/api/v1/siguientes" and _es_positivo_con_cuerpo(case)
    ):
        return
    sesion = FabricaSesiones()
    try:
        cola = RepositorioSiguientesSqlAlchemy(sesion).listar()
    finally:
        sesion.close()
    case.body["entradas"] = [
        {"tarea_id": t.tarea_id, "subtarea_id": t.subtarea_id} for t in cola[::-1]
    ]


def _es_positivo_con_cuerpo(case: schemathesis.Case) -> bool:
    meta = case.meta
    return meta is not None and meta.generation.mode.is_positive and isinstance(case.body, dict)


_GRUPO_DEL_CONTRATO = "Grupo del contrato"
_WORKFLOW_DEL_CONTRATO = "Workflow del contrato"


def _id_de_un_workflow() -> int:
    """El id de un workflow guardado, creado si no existe (las peticiones generadas
    pueden haberlos borrado todos)."""
    sesion = FabricaSesiones()
    try:
        repositorio = RepositorioWorkflowsSqlAlchemy(sesion)
        workflow = next(iter(repositorio.listar()), None)
        if workflow is None:
            workflow = repositorio.crear(_WORKFLOW_DEL_CONTRATO)
        return workflow.id
    finally:
        sesion.close()


def _asignar_workflows_que_existen(case: schemathesis.Case) -> None:
    """Como con los grupos: JSON Schema no puede exigir que `workflow_id` sea un
    workflow guardado (si no, 422). En los casos válidos se envía el de uno que existe."""
    if (
        case.method in ("POST", "PUT")
        and case.path in ("/api/v1/tareas", "/api/v1/tareas/{id_tarea}")
        and _es_positivo_con_cuerpo(case)
        and case.body.get("workflow_id") is not None
    ):
        case.body["workflow_id"] = _id_de_un_workflow()


def _grupo_con_estados() -> GrupoEstados:
    """Un grupo con dos estados, creado si no existe (las peticiones generadas pueden
    haberlo renombrado o borrado, o haberle quitado los estados)."""
    sesion = FabricaSesiones()
    try:
        repositorio = RepositorioGruposEstadosSqlAlchemy(sesion)
        grupo = next((g for g in repositorio.listar() if len(g.estados) >= 2), None)
        if grupo is not None:
            return grupo
        try:
            grupo = repositorio.crear(_GRUPO_DEL_CONTRATO)
        except NombreDuplicadoError:
            grupo = next(g for g in repositorio.listar() if g.nombre == _GRUPO_DEL_CONTRATO)
        while len(grupo.estados) < 2:
            grupo = repositorio.anadir_estado(grupo.id, f"Estado {len(grupo.estados) + 1}")
        return grupo
    finally:
        sesion.close()


def _asignar_grupos_que_existen(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que `grupo_estados_id` sea un grupo guardado y con
    estados (si no, 422). En los casos que el contrato da por válidos se envía el de un
    grupo con estados, para seguir probando el 200/201."""
    if (
        case.method in ("POST", "PUT")
        and case.path in ("/api/v1/tareas", "/api/v1/tareas/{id_tarea}")
        and _es_positivo_con_cuerpo(case)
        and case.body.get("grupo_estados_id") is not None
    ):
        case.body["grupo_estados_id"] = _grupo_con_estados().id


def _mover_a_un_estado_del_grupo_de_la_tarea(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que `estado_id` sea un estado del grupo de la tarea
    (si no, 422). En los casos válidos, si la tarea existe se le asigna un grupo con
    estados y se pide su último estado; si no existe, el 404 es válido."""
    if not (case.path == "/api/v1/tareas/{id_tarea}/estado" and _es_positivo_con_cuerpo(case)):
        return
    id_tarea = (case.path_parameters or {}).get("id_tarea")
    grupo = _grupo_con_estados()
    sesion = FabricaSesiones()
    try:
        sesion.execute(
            text("UPDATE tareas SET grupo_estados_id = :grupo, estado_id = :estado WHERE id = :id"),
            {"grupo": grupo.id, "estado": grupo.estados[0].id, "id": id_tarea},
        )
        sesion.commit()
    finally:
        sesion.close()
    case.body["estado_id"] = grupo.estados[-1].id


def _reordenar_los_estados_que_existen(case: schemathesis.Case) -> None:
    """Como en los pasos del workflow: en los casos válidos se envían los ids de los
    estados del grupo en orden inverso (si el grupo no existe, el 404 es válido)."""
    if not (
        case.path == "/api/v1/grupos-estados/{id_grupo}/orden" and _es_positivo_con_cuerpo(case)
    ):
        return
    id_grupo = (case.path_parameters or {}).get("id_grupo")
    sesion = FabricaSesiones()
    try:
        grupos = RepositorioGruposEstadosSqlAlchemy(sesion).listar()
    finally:
        sesion.close()
    grupo = next((g for g in grupos if g.id == id_grupo), None)
    if grupo is not None:
        case.body["ids"] = [e.id for e in grupo.estados][::-1]


def _comentar_con_texto_visible_valido(case: schemathesis.Case) -> None:
    """JSON Schema no puede contar el texto visible del HTML: que tenga de 1 a 500
    caracteres sin etiquetas, y que el HTML saneado no pase de 10000 (si no, 422), no
    figura en el contrato más que en la descripción de `texto`. En los casos que el
    contrato da por válidos, si el texto generado no cumple esas reglas se envía uno
    que sí; el resto de la petición se sigue probando entera."""
    if not (
        case.method in ("POST", "PUT")
        and "/comentarios" in case.path
        and _es_positivo_con_cuerpo(case)
        and isinstance(case.body.get("texto"), str)
    ):
        return
    try:
        ComentarioCrearEsquema(texto=case.body["texto"])
    except ValidationError:
        case.body["texto"] = "Comentario del contrato"


def _hibernar_con_comentario_valido(case: schemathesis.Case) -> None:
    """El comentario opcional de `POST /tareas/{id}/hibernar` sigue las mismas reglas
    del texto visible que el alta de un comentario, que JSON Schema no puede expresar
    (ver `_comentar_con_texto_visible_valido`): en los casos que el contrato da por
    válidos, si el comentario generado no las cumple se envía uno que sí."""
    if not (
        case.method == "POST"
        and case.path.endswith("/hibernar")
        and _es_positivo_con_cuerpo(case)
        and isinstance(case.body.get("comentario"), str)
    ):
        return
    try:
        ComentarioCrearEsquema(texto=case.body["comentario"])
    except ValidationError:
        case.body["comentario"] = "Comentario del contrato"


def _vincular_sin_la_propia_tarea(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que `ids` no incluya el id de la ruta (si no, 422):
    en los casos que el contrato da por válidos se quita la propia tarea de `ids`, y
    si no queda ninguno se vincula con otro id."""
    if not (
        case.method == "POST"
        and case.path == "/api/v1/tareas/{id_tarea}/vinculadas"
        and _es_positivo_con_cuerpo(case)
        and isinstance(case.body.get("ids"), list)
    ):
        return
    # Los parámetros de la ruta llegan como texto.
    try:
        id_tarea = int((case.path_parameters or {}).get("id_tarea"))
    except (TypeError, ValueError):
        return
    ids = [i for i in case.body["ids"] if i != id_tarea]
    case.body["ids"] = ids or [id_tarea + 1]


def _subir_una_imagen_de_verdad(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que el archivo sea una imagen PNG, JPEG, GIF o
    WebP por su contenido (si no, 422). En los casos que el contrato da por válidos
    se envía una imagen PNG real, con la cabecera que exige la subida (la de la
    propia aplicación, 403 si no); los inválidos se envían tal cual."""
    if case.method == "POST" and case.path == "/api/v1/imagenes" and _es_positivo_con_cuerpo(case):
        case.body["archivo"] = imagenes_de_prueba.PNG
        case.headers = {**(case.headers or {}), "X-Requested-With": "gestor-tareas"}


def _preguntar_terminando_en_el_usuario(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que el último mensaje de la conversación sea del
    `usuario` (si no, 422): en los casos que el contrato da por válidos se le pone ese
    rol al último; el resto de la conversación se sigue probando entera."""
    if not (case.path == "/api/v1/conocimiento/preguntar" and _es_positivo_con_cuerpo(case)):
        return
    mensajes = case.body.get("mensajes")
    if isinstance(mensajes, list) and mensajes and isinstance(mensajes[-1], dict):
        mensajes[-1]["rol"] = "usuario"


_PENDIENTES = "/api/v1/servicios/{id_servicio}/consumos-pendientes"


def _redondear_a_dos_decimales(cuerpo: dict, campo: str, minimo: Decimal, maximo: Decimal) -> None:
    valor = cuerpo.get(campo)
    if isinstance(valor, bool) or not isinstance(valor, int | float):
        return
    redondeado = Decimal(str(valor)).quantize(Decimal("0.01"))
    cuerpo[campo] = float(min(max(redondeado, minimo), maximo))


def _horas_con_dos_decimales(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir de forma fiable que las horas de una CPO, de un
    consumo o de un consumo pendiente, ni la tarifa o lo facturado de una CPO, tengan
    como mucho 2 decimales (`multipleOf: 0.01` falla con la coma flotante; si no, 422).
    En los casos que el contrato da por válidos se redondean a 2 decimales, sin salirse
    de sus límites."""
    es_cpo = case.path.startswith("/api/v1/cpos")
    if not ((es_cpo or case.path.startswith(_PENDIENTES)) and _es_positivo_con_cuerpo(case)):
        return
    centimo = Decimal("0.01")
    es_consumo = "/consumos" in case.path
    maximo = HORAS_MAXIMAS_CONSUMO if es_consumo else HORAS_MAXIMAS_CPO
    _redondear_a_dos_decimales(case.body, "horas", centimo, maximo)
    if es_cpo and not es_consumo:
        _redondear_a_dos_decimales(case.body, "tarifa", centimo, TARIFA_MAXIMA)
        _redondear_a_dos_decimales(case.body, "facturado", Decimal(0), FACTURADO_MAXIMO)


_SERVICIO_DEL_CONTRATO = ("Cliente del contrato", "Servicio del contrato")
_PERSONA_DEL_CONTRATO = "Persona del contrato"


def _servicio_con_una_persona() -> tuple[int, int]:
    """El id de un servicio con alguna persona asociada y el de esa persona, creados si
    no existen (las peticiones generadas pueden haberlos borrado o desasociado)."""
    sesion = FabricaSesiones()
    try:
        servicios = RepositorioServiciosSqlAlchemy(sesion)
        for servicio in servicios.listar():
            personas = servicios.personas(servicio.id)
            if personas:
                return servicio.id, personas[0].id
        catalogo = RepositorioPersonasSqlAlchemy(sesion)
        persona = next(iter(catalogo.listar()), None) or catalogo.crear(_PERSONA_DEL_CONTRATO)
        servicio = next(iter(servicios.listar()), None) or servicios.crear(*_SERVICIO_DEL_CONTRATO)
        servicios.asignar_personas(servicio.id, [persona.id])
        return servicio.id, persona.id
    finally:
        sesion.close()


def _ids_de_las_personas_de_la_cpo(id_cpo: object) -> list[int] | None:
    try:
        id_cpo = int(id_cpo)  # Los parámetros de la ruta llegan como texto.
    except (TypeError, ValueError):
        return None
    sesion = FabricaSesiones()
    try:
        cpo = next((c for c in RepositorioCposSqlAlchemy(sesion).listar() if c.id == id_cpo), None)
    finally:
        sesion.close()
    return None if cpo is None else [p.id for p in cpo.personas]


def _cpos_con_personas_asociadas(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que las personas de una CPO sean de su servicio, ni
    que la persona de un consumo sea de la CPO (si no, 422). En los casos que el
    contrato da por válidos: el alta usa un servicio con una persona asociada; la
    edición, las personas actuales de la CPO; y el consumo, una persona de la CPO (si
    la CPO no existe, el 404 es válido)."""
    if not (case.path.startswith("/api/v1/cpos") and _es_positivo_con_cuerpo(case)):
        return
    id_cpo = (case.path_parameters or {}).get("id_cpo")
    if case.method == "POST" and case.path == "/api/v1/cpos":
        case.body["servicio_id"], id_persona = _servicio_con_una_persona()
        case.body["personas"] = [id_persona]
    elif case.method == "PUT" and case.path == "/api/v1/cpos/{id_cpo}":
        personas = _ids_de_las_personas_de_la_cpo(id_cpo)
        if personas:
            case.body["personas"] = personas
    elif case.method == "POST" and case.path == "/api/v1/cpos/{id_cpo}/consumos":
        personas = _ids_de_las_personas_de_la_cpo(id_cpo)
        if personas:
            case.body["persona_id"] = personas[0]


def _pendientes_de_personas_del_servicio(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir que la persona de unas horas pendientes sea del
    servicio, ni que la CPO a la que se asignan sea del servicio y tenga a esa persona
    (si no, 422). En los casos que el contrato da por válidos: el alta usa un servicio
    con una persona asociada; la asignación, una CPO del servicio con la persona del
    pendiente o, si no la hay, una CPO que no existe (el 404 es válido). Si el pendiente
    no existe, el 404 también lo es."""
    if not (case.path.startswith(_PENDIENTES) and _es_positivo_con_cuerpo(case)):
        return
    parametros = case.path_parameters if case.path_parameters is not None else {}
    if case.method == "POST" and case.path == _PENDIENTES:
        id_servicio, id_persona = _servicio_con_una_persona()
        parametros["id_servicio"] = id_servicio
        case.path_parameters = parametros
        case.body["persona_id"] = id_persona
    elif case.method == "POST" and case.path == f"{_PENDIENTES}/{{id_pendiente}}/asignar":
        try:
            id_servicio = int(parametros.get("id_servicio"))
            id_pendiente = int(parametros.get("id_pendiente"))
        except (TypeError, ValueError):
            return
        sesion = FabricaSesiones()
        try:
            pendientes = RepositorioConsumosPendientesSqlAlchemy(sesion).listar(id_servicio)
            pendiente = next((p for p in pendientes if p.id == id_pendiente), None)
            if pendiente is None:
                return
            cpos = RepositorioCposSqlAlchemy(sesion).listar_de_servicio(id_servicio)
        except EntidadNoEncontradaError:
            return  # Sin servicio no hay pendiente: el 404 es válido.
        finally:
            sesion.close()
        cpo = next((c for c in cpos if pendiente.persona in c.personas), None)
        case.body["cpo_id"] = cpo.id if cpo is not None else 0


_CONTENIDO_GANTT = "/api/v1/gantt/{id_diagrama}/contenido"
_DIAGRAMA_DEL_CONTRATO = "Diagrama del contrato"


def _id_de_un_diagrama() -> int:
    """El id de un diagrama de Gantt guardado, creado si no existe."""
    sesion = FabricaSesiones()
    try:
        repositorio = RepositorioDiagramasGanttSqlAlchemy(sesion)
        diagrama = next(iter(repositorio.listar()), None)
        if diagrama is None:
            diagrama = repositorio.crear(_DIAGRAMA_DEL_CONTRATO, None, datetime(2026, 12, 4))
        return diagrama.id
    finally:
        sesion.close()


def _contenido_gantt_valido(case: schemathesis.Case) -> None:
    """JSON Schema no puede exigir claves únicas, `inicio ≤ fin`, hitos de un día, que
    padres y enlaces apunten a claves de la petición ni que no haya ciclos ni enlaces
    repetidos (si no, 422). En los casos que el contrato da por válidos se renombran
    las claves, se ordenan las fechas, se quitan los padres, los enlaces unen las dos
    primeras tareas (uno por tipo) y se usa un diagrama que existe."""
    if not (
        case.method == "PUT" and case.path == _CONTENIDO_GANTT and _es_positivo_con_cuerpo(case)
    ):
        return
    tareas = case.body.get("tareas") or []
    for indice, tarea in enumerate(tareas):
        tarea["clave"] = f"t{indice}"
        tarea["padre"] = None
        # "YYYY-MM-DD" con años de 4 cifras: el orden de los textos es el de las fechas.
        if tarea["tipo"] == "hito" or tarea["fin"] < tarea["inicio"]:
            tarea["fin"] = tarea["inicio"]
    tipos = dict.fromkeys(e["tipo"] for e in case.body.get("enlaces") or [])
    case.body["enlaces"] = (
        [{"origen": "t0", "destino": "t1", "tipo": tipo} for tipo in tipos]
        if len(tareas) >= 2
        else []
    )
    parametros = case.path_parameters if case.path_parameters is not None else {}
    parametros["id_diagrama"] = _id_de_un_diagrama()
    case.path_parameters = parametros


@esquema.parametrize()
def test_la_api_cumple_su_contrato_openapi(case: schemathesis.Case) -> None:
    """Genera peticiones a partir del OpenAPI y valida que las respuestas cumplen el esquema."""
    _respetar_orden_de_las_fechas(case)
    _vencer_no_antes_de_la_creacion(case)
    _respetar_el_orden_del_rango_del_historial(case)
    _reordenar_los_pasos_que_existen(case)
    _reordenar_la_cola_que_existe(case)
    _asignar_grupos_que_existen(case)
    _asignar_workflows_que_existen(case)
    _mover_a_un_estado_del_grupo_de_la_tarea(case)
    _reordenar_los_estados_que_existen(case)
    _comentar_con_texto_visible_valido(case)
    _hibernar_con_comentario_valido(case)
    _vincular_sin_la_propia_tarea(case)
    _subir_una_imagen_de_verdad(case)
    _preguntar_terminando_en_el_usuario(case)
    _horas_con_dos_decimales(case)
    _cpos_con_personas_asociadas(case)
    _pendientes_de_personas_del_servicio(case)
    _contenido_gantt_valido(case)
    excluidos = _CHECKS_EXCLUIDOS_POR_RUTA.get(case.path)
    case.call_and_validate(excluded_checks=excluidos or None)
