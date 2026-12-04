"""API de los diagramas de Gantt: alta, listado, consulta, edición y borrado de los
diagramas, y reemplazo de su contenido (tareas y enlaces) en una transacción, con sus
reglas y mensajes de error."""

import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from gestor_tareas.infraestructura.persistencia.modelos import (
    EnlaceGanttModelo,
    TareaGanttModelo,
)
from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from gestor_tareas.main import crear_aplicacion
from tests.integracion.tablas import vaciar_tablas

_GANTT = "/api/v1/gantt"
_NO_ENCONTRADO = {"detalle": "Diagrama no encontrado"}
_DUPLICADO = {"detalle": "Ya existe un diagrama con ese nombre."}
_COLORES_POR_DEFECTO = {
    "tarea": "#3b82f6",
    "subtarea": "#0ea5e9",
    "resumen": "#059669",
    "hito": "#9333ea",
}
_FECHA_HORA = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$")


@pytest.fixture
def cliente() -> TestClient:
    sesion = FabricaSesiones()
    try:
        vaciar_tablas(sesion)
    finally:
        sesion.close()
    return TestClient(crear_aplicacion())


def _crear(cliente: TestClient, nombre: str, descripcion: str | None = None) -> dict:
    respuesta = cliente.post(_GANTT, json={"nombre": nombre, "descripcion": descripcion})
    assert respuesta.status_code == 201, respuesta.text
    return respuesta.json()


def _tarea(clave: str, texto: str | None = None, **cambios: object) -> dict:
    return {
        "clave": clave,
        "texto": texto or f"Tarea {clave}",
        "inicio": "2026-12-01",
        "fin": "2026-12-03",
        "progreso": 0,
        "tipo": "tarea",
        "padre": None,
    } | cambios


def _enlace(origen: str, destino: str, tipo: str = "fin_inicio") -> dict:
    return {"origen": origen, "destino": destino, "tipo": tipo}


def _guardar(cliente: TestClient, id_diagrama: int, tareas: list, enlaces: list | None = None):
    return cliente.put(
        f"{_GANTT}/{id_diagrama}/contenido", json={"tareas": tareas, "enlaces": enlaces or []}
    )


def _filas(modelo: type) -> int:
    sesion = FabricaSesiones()
    try:
        return sesion.scalar(select(func.count()).select_from(modelo))
    finally:
        sesion.close()


# --- Diagramas ---------------------------------------------------------------------


def test_empieza_vacio(cliente: TestClient) -> None:
    assert cliente.get(_GANTT).json() == []


def test_alta_recorta_y_devuelve_el_diagrama_sin_tareas(cliente: TestClient) -> None:
    creado = _crear(cliente, "  Plan 2027 ", "  Lanzamiento ")

    assert set(creado) == {
        "id",
        "nombre",
        "descripcion",
        "actualizado",
        "colores",
        "tareas",
        "enlaces",
    }
    assert creado["colores"] == _COLORES_POR_DEFECTO
    assert (creado["nombre"], creado["descripcion"]) == ("Plan 2027", "Lanzamiento")
    assert (creado["tareas"], creado["enlaces"]) == ([], [])
    assert _FECHA_HORA.fullmatch(creado["actualizado"])
    assert cliente.get(f"{_GANTT}/{creado['id']}").json() == creado
    assert cliente.get(_GANTT).json() == [
        {
            "id": creado["id"],
            "nombre": "Plan 2027",
            "descripcion": "Lanzamiento",
            "num_tareas": 0,
            "inicio": None,
            "fin": None,
            "actualizado": creado["actualizado"],
        }
    ]


@pytest.mark.parametrize("descripcion", [None, "", "   "])
def test_la_descripcion_vacia_es_null(cliente: TestClient, descripcion: str | None) -> None:
    assert _crear(cliente, "Plan", descripcion)["descripcion"] is None


def test_lista_por_nombre_sin_mayusculas_ni_acentos(cliente: TestClient) -> None:
    for nombre in ("zeta", "Ábaco", "beta", "Alfa"):
        _crear(cliente, nombre)

    assert [d["nombre"] for d in cliente.get(_GANTT).json()] == ["Ábaco", "Alfa", "beta", "zeta"]


@pytest.mark.parametrize("nombre", ["Plan", "PLAN", "  plan "])
def test_nombre_repetido_sin_distinguir_mayusculas_responde_409(
    cliente: TestClient, nombre: str
) -> None:
    _crear(cliente, "Plan")

    respuesta = cliente.post(_GANTT, json={"nombre": nombre})

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADO
    assert len(cliente.get(_GANTT).json()) == 1


@pytest.mark.parametrize(
    "cuerpo",
    [
        {"nombre": ""},
        {"nombre": "   "},
        {"nombre": "x" * 201},
        {"nombre": "Plan", "descripcion": "d" * 1001},
        {},
    ],
)
def test_alta_invalida_responde_422(cliente: TestClient, cuerpo: dict) -> None:
    assert cliente.post(_GANTT, json=cuerpo).status_code == 422
    assert cliente.get(_GANTT).json() == []


def test_editar_cambia_nombre_y_descripcion_y_marca_la_modificacion(cliente: TestClient) -> None:
    creado = _crear(cliente, "Plan", "Antes")
    _guardar(cliente, creado["id"], [_tarea("a")])

    respuesta = cliente.put(
        f"{_GANTT}/{creado['id']}", json={"nombre": " Plan B ", "descripcion": ""}
    )

    assert respuesta.status_code == 200
    editado = respuesta.json()
    assert (editado["nombre"], editado["descripcion"]) == ("Plan B", None)
    assert [t["texto"] for t in editado["tareas"]] == ["Tarea a"]
    assert editado["actualizado"] >= creado["actualizado"]
    assert cliente.get(f"{_GANTT}/{creado['id']}").json() == editado


def test_editar_con_el_nombre_de_otro_responde_409_y_no_cambia(cliente: TestClient) -> None:
    _crear(cliente, "Plan")
    otro = _crear(cliente, "Otro")

    respuesta = cliente.put(f"{_GANTT}/{otro['id']}", json={"nombre": "plan"})

    assert respuesta.status_code == 409
    assert respuesta.json() == _DUPLICADO
    assert cliente.get(f"{_GANTT}/{otro['id']}").json()["nombre"] == "Otro"


def test_editar_cambiando_solo_las_mayusculas_de_su_nombre(cliente: TestClient) -> None:
    creado = _crear(cliente, "plan")

    respuesta = cliente.put(f"{_GANTT}/{creado['id']}", json={"nombre": "Plan"})

    assert respuesta.status_code == 200
    assert respuesta.json()["nombre"] == "Plan"


def test_diagrama_que_no_existe_responde_404(cliente: TestClient) -> None:
    assert cliente.get(f"{_GANTT}/999").json() == _NO_ENCONTRADO
    assert cliente.get(f"{_GANTT}/999").status_code == 404
    assert cliente.put(f"{_GANTT}/999", json={"nombre": "X"}).status_code == 404
    assert cliente.delete(f"{_GANTT}/999").status_code == 404
    respuesta = _guardar(cliente, 999, [_tarea("a")])
    assert (respuesta.status_code, respuesta.json()) == (404, _NO_ENCONTRADO)


def test_borrar_elimina_el_diagrama_con_sus_tareas_y_enlaces(cliente: TestClient) -> None:
    creado = _crear(cliente, "Plan")
    otro = _crear(cliente, "Otro")
    _guardar(
        cliente,
        creado["id"],
        [
            _tarea("a", tipo="resumen"),
            _tarea("b", padre="a"),
            _tarea("c", padre="b"),
            _tarea("d"),
        ],
        [_enlace("b", "c"), _enlace("c", "d")],
    )
    _guardar(cliente, otro["id"], [_tarea("x")])

    respuesta = cliente.delete(f"{_GANTT}/{creado['id']}")

    assert respuesta.status_code == 204
    assert cliente.get(f"{_GANTT}/{creado['id']}").status_code == 404
    assert [d["nombre"] for d in cliente.get(_GANTT).json()] == ["Otro"]
    assert _filas(TareaGanttModelo) == 1
    assert _filas(EnlaceGanttModelo) == 0


# --- Contenido ---------------------------------------------------------------------


def test_guardar_contenido_devuelve_ids_nuevos_en_su_orden(cliente: TestClient) -> None:
    creado = _crear(cliente, "Plan")

    respuesta = _guardar(
        cliente,
        creado["id"],
        [
            _tarea("hija", "Diseño", padre="fase", progreso=40, inicio="2026-12-02"),
            _tarea("fase", "  Fase 1 ", tipo="resumen", inicio="2026-11-30", fin="2026-12-10"),
            _tarea("hito", "Entrega", tipo="hito", inicio="2026-12-10", fin="2026-12-10"),
        ],
        [_enlace("hija", "hito"), _enlace("hija", "hito", "fin_fin")],
    )

    assert respuesta.status_code == 200, respuesta.text
    diagrama = respuesta.json()
    hija, fase, hito = diagrama["tareas"]
    assert [t["texto"] for t in diagrama["tareas"]] == ["Diseño", "Fase 1", "Entrega"]
    assert hija == {
        "id": hija["id"],
        "texto": "Diseño",
        "inicio": "2026-12-02",
        "fin": "2026-12-03",
        "progreso": 40,
        "tipo": "tarea",
        "padre": fase["id"],
    }
    assert (fase["padre"], fase["tipo"], hito["tipo"]) == (None, "resumen", "hito")
    assert [{k: e[k] for k in ("origen", "destino", "tipo")} for e in diagrama["enlaces"]] == [
        {"origen": hija["id"], "destino": hito["id"], "tipo": "fin_inicio"},
        {"origen": hija["id"], "destino": hito["id"], "tipo": "fin_fin"},
    ]
    assert diagrama["actualizado"] >= creado["actualizado"]
    assert cliente.get(f"{_GANTT}/{creado['id']}").json() == diagrama
    assert cliente.get(_GANTT).json()[0] | {"actualizado": None} == {
        "id": creado["id"],
        "nombre": "Plan",
        "descripcion": None,
        "num_tareas": 3,
        "inicio": "2026-11-30",
        "fin": "2026-12-10",
        "actualizado": None,
    }


def test_guardar_los_colores_del_diagrama_y_conservarlos_si_no_se_envian(
    cliente: TestClient,
) -> None:
    creado = _crear(cliente, "Plan")
    colores = {"tarea": "#FF0000", "subtarea": "#00ff00", "resumen": "#0000FF", "hito": "#123abc"}

    respuesta = cliente.put(
        f"{_GANTT}/{creado['id']}/contenido",
        json={"tareas": [_tarea("a")], "enlaces": [], "colores": colores},
    )

    assert respuesta.status_code == 200, respuesta.text
    guardados = {"tarea": "#ff0000", "subtarea": "#00ff00", "resumen": "#0000ff", "hito": "#123abc"}
    assert respuesta.json()["colores"] == guardados
    assert cliente.get(f"{_GANTT}/{creado['id']}").json()["colores"] == guardados

    sin_colores = _guardar(cliente, creado["id"], [_tarea("b")])
    assert sin_colores.json()["colores"] == guardados
    # Editar el nombre tampoco los cambia.
    editado = cliente.put(f"{_GANTT}/{creado['id']}", json={"nombre": "Otro"})
    assert editado.json()["colores"] == guardados


@pytest.mark.parametrize("color", ["rojo", "#fff", "#12345g", "123456", "#1234567", None])
def test_color_invalido_responde_422_y_no_guarda_nada(cliente: TestClient, color: object) -> None:
    creado = _crear(cliente, "Plan")
    colores = _COLORES_POR_DEFECTO | {"hito": color}

    respuesta = cliente.put(
        f"{_GANTT}/{creado['id']}/contenido",
        json={"tareas": [_tarea("a")], "enlaces": [], "colores": colores},
    )

    assert respuesta.status_code == 422
    detalle = cliente.get(f"{_GANTT}/{creado['id']}").json()
    assert (detalle["tareas"], detalle["colores"]) == ([], _COLORES_POR_DEFECTO)


def test_guardar_reemplaza_todo_el_contenido_anterior(cliente: TestClient) -> None:
    creado = _crear(cliente, "Plan")
    antes = _guardar(cliente, creado["id"], [_tarea("a"), _tarea("b")], [_enlace("a", "b")])
    ids_antes = {t["id"] for t in antes.json()["tareas"]}

    despues = _guardar(cliente, creado["id"], [_tarea("nueva", "Nueva")]).json()

    assert [t["texto"] for t in despues["tareas"]] == ["Nueva"]
    assert despues["tareas"][0]["id"] not in ids_antes
    assert despues["enlaces"] == []
    assert _filas(TareaGanttModelo) == 1
    assert _filas(EnlaceGanttModelo) == 0

    vacio = _guardar(cliente, creado["id"], []).json()
    assert (vacio["tareas"], vacio["enlaces"]) == ([], [])
    assert cliente.get(_GANTT).json()[0]["num_tareas"] == 0
    assert cliente.get(_GANTT).json()[0]["inicio"] is None


def test_guardar_una_jerarquia_profunda_y_borrarla(cliente: TestClient) -> None:
    """Más niveles que los 15 de cascada de InnoDB: el reemplazo y el borrado no
    dependen de encadenar cascadas entre tareas."""
    creado = _crear(cliente, "Plan")
    tareas = [_tarea("0")] + [_tarea(str(i), padre=str(i - 1)) for i in range(1, 25)]

    assert _guardar(cliente, creado["id"], tareas).status_code == 200
    assert _guardar(cliente, creado["id"], tareas).status_code == 200
    assert cliente.delete(f"{_GANTT}/{creado['id']}").status_code == 204
    assert _filas(TareaGanttModelo) == 0


@pytest.mark.parametrize(
    ("tareas", "enlaces", "mensaje"),
    [
        (
            [_tarea("a"), _tarea("a", "Otra")],
            [],
            "Las claves de las tareas deben ser únicas.",
        ),
        (
            [_tarea("a", "Diseño", inicio="2026-12-05", fin="2026-12-04")],
            [],
            "La tarea «Diseño» termina antes de empezar.",
        ),
        (
            [_tarea("h", "Entrega", tipo="hito", inicio="2026-12-01", fin="2026-12-02")],
            [],
            "El hito «Entrega» debe empezar y terminar el mismo día.",
        ),
        (
            [_tarea("a", "Pruebas", padre="x")],
            [],
            "La tarea «Pruebas» tiene un padre que no existe.",
        ),
        (
            [_tarea("a", padre="a")],
            [],
            "Las tareas no pueden ser padres de sí mismas ni formar ciclos.",
        ),
        (
            [_tarea("a", padre="b"), _tarea("b", padre="a")],
            [],
            "Las tareas no pueden ser padres de sí mismas ni formar ciclos.",
        ),
        (
            [_tarea("a")],
            [_enlace("a", "x")],
            "Un enlace apunta a una tarea que no existe.",
        ),
        (
            [_tarea("a")],
            [_enlace("a", "a")],
            "Un enlace no puede unir una tarea consigo misma.",
        ),
        (
            [_tarea("a"), _tarea("b")],
            [_enlace("a", "b", "inicio_fin"), _enlace("a", "b", "inicio_fin")],
            "Hay enlaces repetidos.",
        ),
    ],
)
def test_contenido_invalido_responde_422_y_deja_el_anterior_intacto(
    cliente: TestClient, tareas: list, enlaces: list, mensaje: str
) -> None:
    creado = _crear(cliente, "Plan")
    guardado = _guardar(cliente, creado["id"], [_tarea("p"), _tarea("q")], [_enlace("p", "q")])

    respuesta = _guardar(cliente, creado["id"], tareas, enlaces)

    assert respuesta.status_code == 422
    assert respuesta.json() == {"detalle": mensaje}
    assert cliente.get(f"{_GANTT}/{creado['id']}").json() == guardado.json()


@pytest.mark.parametrize(
    "cambios",
    [
        {"texto": "  "},
        {"inicio": "2026-02-30"},
        {"progreso": 101},
        {"progreso": -1},
        {"tipo": "fase"},
        {"clave": "c" * 65},
    ],
)
def test_tarea_mal_formada_responde_422_sin_guardar(cliente: TestClient, cambios: dict) -> None:
    creado = _crear(cliente, "Plan")

    respuesta = _guardar(cliente, creado["id"], [_tarea("a") | cambios])

    assert respuesta.status_code == 422
    assert cliente.get(f"{_GANTT}/{creado['id']}").json()["tareas"] == []


def test_limites_de_tareas_y_enlaces(cliente: TestClient) -> None:
    creado = _crear(cliente, "Plan")
    tareas = [_tarea(str(i)) for i in range(500)]
    enlaces = [
        _enlace(str(i), str(i + 1), tipo)
        for i in range(250)
        for tipo in ("fin_inicio", "inicio_inicio", "fin_fin", "inicio_fin")
    ]

    respuesta = _guardar(cliente, creado["id"], tareas, enlaces)
    assert respuesta.status_code == 200, respuesta.text
    assert (len(respuesta.json()["tareas"]), len(respuesta.json()["enlaces"])) == (500, 1000)

    assert _guardar(cliente, creado["id"], [*tareas, _tarea("otra")]).status_code == 422
    demasiados = [*enlaces, _enlace("0", "2")]
    assert _guardar(cliente, creado["id"], tareas, demasiados).status_code == 422
    assert _filas(TareaGanttModelo) == 500
