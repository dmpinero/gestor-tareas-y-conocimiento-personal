"""Esquemas de los diagramas de Gantt: recortes, límites, fechas "YYYY-MM-DD", progreso
entero de 0 a 100, tipos y el contrato publicado."""

from datetime import date

import pytest
from pydantic import ValidationError

from gestor_tareas.interfaces.api.v1.esquemas.gantt import (
    ContenidoGanttEsquema,
    DiagramaEsquema,
)


def _tarea(**cambios: object) -> dict:
    return {
        "clave": "a",
        "texto": "Tarea",
        "inicio": "2026-12-01",
        "fin": "2026-12-03",
        "progreso": 0,
        "tipo": "tarea",
        "padre": None,
    } | cambios


def _contenido(*tareas: dict, enlaces: list | None = None) -> ContenidoGanttEsquema:
    return ContenidoGanttEsquema.model_validate({"tareas": list(tareas), "enlaces": enlaces or []})


def test_el_diagrama_recorta_y_la_descripcion_vacia_es_null() -> None:
    datos = DiagramaEsquema.model_validate({"nombre": "  Plan ", "descripcion": "  \t "})

    assert (datos.nombre, datos.descripcion) == ("Plan", None)
    assert DiagramaEsquema.model_validate({"nombre": "P"}).descripcion is None
    assert DiagramaEsquema.model_validate({"nombre": "P", "descripcion": " d "}).descripcion == "d"


@pytest.mark.parametrize(
    "datos",
    [
        {"nombre": "   "},
        {"nombre": "x" * 201},
        {"nombre": "P", "descripcion": "d" * 1001},
    ],
)
def test_limites_del_diagrama(datos: dict) -> None:
    with pytest.raises(ValidationError):
        DiagramaEsquema.model_validate(datos)


def test_los_limites_justos_del_diagrama_se_admiten() -> None:
    datos = DiagramaEsquema.model_validate({"nombre": "x" * 200, "descripcion": "d" * 1000})

    assert len(datos.nombre) == 200


def test_la_tarea_recorta_el_texto_y_convierte_fechas_y_progreso() -> None:
    contenido = _contenido(_tarea(texto="  Diseño ", progreso=100.0, padre="b"), _tarea(clave="b"))
    tarea = contenido.a_dominio().tareas[0]

    assert (tarea.texto, tarea.inicio, tarea.fin, tarea.progreso, tarea.padre) == (
        "Diseño",
        date(2026, 12, 1),
        date(2026, 12, 3),
        100,
        "b",
    )


@pytest.mark.parametrize(
    "cambios",
    [
        {"clave": ""},
        {"clave": "c" * 65},
        {"texto": " "},
        {"texto": "t" * 201},
        {"inicio": "2026-02-30"},
        {"inicio": "2026-12-01T00:00:00"},
        {"fin": 20261201},
        {"progreso": -1},
        {"progreso": 101},
        {"progreso": 2.5},
        {"progreso": True},
        {"progreso": "5"},
        {"tipo": "fase"},
    ],
)
def test_tareas_invalidas(cambios: dict) -> None:
    with pytest.raises(ValidationError):
        _contenido(_tarea(**cambios))


def test_tipos_de_enlace() -> None:
    tareas = (_tarea(), _tarea(clave="b"))
    for tipo in ("fin_inicio", "inicio_inicio", "fin_fin", "inicio_fin"):
        enlace = _contenido(*tareas, enlaces=[{"origen": "a", "destino": "b", "tipo": tipo}])
        assert enlace.a_dominio().enlaces[0].tipo == tipo
    with pytest.raises(ValidationError):
        _contenido(*tareas, enlaces=[{"origen": "a", "destino": "b", "tipo": "otro"}])


def test_maximo_de_tareas_y_enlaces() -> None:
    tareas = [_tarea(clave=str(i)) for i in range(500)]
    enlace = {"origen": "0", "destino": "1", "tipo": "fin_inicio"}

    assert len(_contenido(*tareas, enlaces=[enlace] * 1000).tareas) == 500
    with pytest.raises(ValidationError):
        _contenido(*tareas, _tarea(clave="otra"))
    with pytest.raises(ValidationError):
        _contenido(*tareas, enlaces=[enlace] * 1001)


def test_los_colores_son_opcionales_y_se_guardan_en_minusculas() -> None:
    assert _contenido(_tarea()).a_dominio().colores is None

    contenido = ContenidoGanttEsquema.model_validate(
        {
            "tareas": [],
            "enlaces": [],
            "colores": {
                "tarea": "#AABBCC",
                "subtarea": "#0ea5e9",
                "resumen": "#059669",
                "hito": "#9333EA",
            },
        }
    ).a_dominio()

    assert contenido.colores is not None
    assert (contenido.colores.tarea, contenido.colores.hito) == ("#aabbcc", "#9333ea")


@pytest.mark.parametrize("color", ["#abc", "azul", "#gggggg", " #aabbcc", 123])
def test_colores_invalidos(color: object) -> None:
    colores = {"tarea": color, "subtarea": "#0ea5e9", "resumen": "#059669", "hito": "#9333ea"}
    with pytest.raises(ValidationError):
        ContenidoGanttEsquema.model_validate({"tareas": [], "enlaces": [], "colores": colores})
