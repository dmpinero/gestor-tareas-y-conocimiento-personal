"""Reglas de los diagramas de Gantt: validación del contenido (tareas y enlaces), orden
del listado, fechas de un diagrama y los mensajes de sus errores."""

from datetime import date, datetime

import pytest

from gestor_tareas.dominio.excepciones import (
    ContenidoGanttInvalidoError,
    EntidadNoEncontradaError,
    NombreDuplicadoError,
)
from gestor_tareas.dominio.gantt.entidades import (
    LONGITUD_MAXIMA_CLAVE,
    LONGITUD_MAXIMA_DESCRIPCION,
    LONGITUD_MAXIMA_NOMBRE,
    LONGITUD_MAXIMA_TEXTO,
    MAXIMO_ENLACES,
    MAXIMO_TAREAS,
    TIPOS_ENLACE,
    TIPOS_TAREA,
    ContenidoGantt,
    EnlaceNuevo,
    ResumenDiagramaGantt,
    TareaNueva,
    ordenar_diagramas,
    validar_contenido,
)
from gestor_tareas.dominio.gantt.errores import diagrama_duplicado, diagrama_no_encontrado

_DIA = date(2026, 12, 1)


def _tarea(
    clave: str,
    texto: str | None = None,
    *,
    inicio: date = _DIA,
    fin: date = date(2026, 12, 5),
    tipo: str = "tarea",
    padre: str | None = None,
) -> TareaNueva:
    return TareaNueva(
        clave=clave,
        texto=texto or f"Tarea {clave}",
        inicio=inicio,
        fin=fin,
        progreso=0,
        tipo=tipo,
        padre=padre,
    )


def _enlace(origen: str, destino: str, tipo: str = "fin_inicio") -> EnlaceNuevo:
    return EnlaceNuevo(origen=origen, destino=destino, tipo=tipo)


def _validar(tareas: list[TareaNueva], enlaces: list[EnlaceNuevo] | None = None) -> None:
    validar_contenido(ContenidoGantt(tareas=tuple(tareas), enlaces=tuple(enlaces or [])))


def _mensaje(tareas: list[TareaNueva], enlaces: list[EnlaceNuevo] | None = None) -> str:
    with pytest.raises(ContenidoGanttInvalidoError) as error:
        _validar(tareas, enlaces)
    return str(error.value)


def test_limites_y_tipos() -> None:
    assert (
        LONGITUD_MAXIMA_NOMBRE,
        LONGITUD_MAXIMA_DESCRIPCION,
        LONGITUD_MAXIMA_CLAVE,
        LONGITUD_MAXIMA_TEXTO,
        MAXIMO_TAREAS,
        MAXIMO_ENLACES,
    ) == (200, 1000, 64, 200, 500, 1000)
    assert TIPOS_TAREA == ("tarea", "resumen", "hito")
    assert TIPOS_ENLACE == ("fin_inicio", "inicio_inicio", "fin_fin", "inicio_fin")


def test_un_contenido_valido_y_el_vacio_no_dan_error() -> None:
    _validar([])
    _validar(
        [
            _tarea("a", tipo="resumen"),
            _tarea("b", padre="a"),
            _tarea("c", padre="b", inicio=_DIA, fin=_DIA, tipo="hito"),
            _tarea("d", inicio=_DIA, fin=_DIA),
        ],
        [
            _enlace("b", "c"),
            _enlace("b", "c", "inicio_inicio"),
            _enlace("c", "b"),
            _enlace("a", "d", "inicio_fin"),
        ],
    )


def test_las_claves_deben_ser_unicas() -> None:
    assert _mensaje([_tarea("a"), _tarea("b"), _tarea("a")]) == (
        "Las claves de las tareas deben ser únicas."
    )


def test_una_tarea_no_puede_terminar_antes_de_empezar() -> None:
    tareas = [_tarea("a"), _tarea("b", "Diseño", inicio=date(2026, 12, 3), fin=date(2026, 12, 2))]

    assert _mensaje(tareas) == "La tarea «Diseño» termina antes de empezar."


def test_un_hito_empieza_y_termina_el_mismo_dia() -> None:
    hito = _tarea("h", "Entrega", inicio=_DIA, fin=date(2026, 12, 2), tipo="hito")

    assert _mensaje([hito]) == "El hito «Entrega» debe empezar y terminar el mismo día."


def test_el_padre_debe_existir() -> None:
    tareas = [_tarea("a"), _tarea("b", "Pruebas", padre="x")]

    assert _mensaje(tareas) == "La tarea «Pruebas» tiene un padre que no existe."


@pytest.mark.parametrize(
    "tareas",
    [
        [_tarea("a", padre="a")],
        [_tarea("a", padre="b"), _tarea("b", padre="a")],
        [_tarea("r"), _tarea("a", padre="c"), _tarea("b", padre="a"), _tarea("c", padre="b")],
    ],
    ids=["a_si_misma", "dos", "tres"],
)
def test_no_hay_padres_de_si_mismas_ni_ciclos(tareas: list[TareaNueva]) -> None:
    assert _mensaje(tareas) == "Las tareas no pueden ser padres de sí mismas ni formar ciclos."


@pytest.mark.parametrize(("origen", "destino"), [("a", "x"), ("x", "a")])
def test_un_enlace_apunta_a_tareas_que_existen(origen: str, destino: str) -> None:
    assert _mensaje([_tarea("a")], [_enlace(origen, destino)]) == (
        "Un enlace apunta a una tarea que no existe."
    )


def test_un_enlace_no_une_una_tarea_consigo_misma() -> None:
    assert _mensaje([_tarea("a")], [_enlace("a", "a")]) == (
        "Un enlace no puede unir una tarea consigo misma."
    )


def test_no_hay_enlaces_repetidos() -> None:
    tareas = [_tarea("a"), _tarea("b")]

    assert _mensaje(tareas, [_enlace("a", "b"), _enlace("a", "b")]) == "Hay enlaces repetidos."


def test_errores_de_los_diagramas() -> None:
    no_encontrado = diagrama_no_encontrado(7)
    duplicado = diagrama_duplicado()

    assert isinstance(no_encontrado, EntidadNoEncontradaError)
    assert str(no_encontrado) == "Diagrama no encontrado"
    assert isinstance(duplicado, NombreDuplicadoError)
    assert str(duplicado) == "Ya existe un diagrama con ese nombre."


def _resumen(id_diagrama: int, nombre: str) -> ResumenDiagramaGantt:
    return ResumenDiagramaGantt(
        id=id_diagrama,
        nombre=nombre,
        descripcion=None,
        num_tareas=0,
        inicio=None,
        fin=None,
        actualizado=datetime(2026, 12, 4, 10, 0, 0),
    )


def test_el_listado_se_ordena_por_nombre_sin_mayusculas_ni_acentos() -> None:
    diagramas = [
        _resumen(1, "zeta"),
        _resumen(2, "Ábaco"),
        _resumen(3, "beta"),
        _resumen(4, "Alfa"),
    ]

    assert [d.nombre for d in ordenar_diagramas(diagramas)] == ["Ábaco", "Alfa", "beta", "zeta"]
