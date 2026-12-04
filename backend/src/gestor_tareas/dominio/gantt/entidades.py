"""Diagramas de Gantt propios: tienen sus tareas (con fechas, progreso, tipo y una
jerarquía de padres) y los enlaces de dependencia entre ellas, guardados aparte de las
tareas de la aplicación."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from gestor_tareas.dominio.gantt.errores import (
    claves_repetidas,
    enlace_a_tarea_inexistente,
    enlace_consigo_misma,
    enlaces_repetidos,
    hito_de_varios_dias,
    padre_inexistente,
    padres_en_ciclo,
    tarea_que_termina_antes_de_empezar,
)
from gestor_tareas.dominio.nombres_catalogo import clave_sin_mayusculas_ni_acentos

LONGITUD_MAXIMA_NOMBRE = 200
LONGITUD_MAXIMA_DESCRIPCION = 1000
LONGITUD_MAXIMA_CLAVE = 64
LONGITUD_MAXIMA_TEXTO = 200
MAXIMO_TAREAS = 500
MAXIMO_ENLACES = 1000
PROGRESO_MAXIMO = 100

TipoTareaGantt = Literal["tarea", "resumen", "hito"]
TipoEnlaceGantt = Literal["fin_inicio", "inicio_inicio", "fin_fin", "inicio_fin"]
TIPOS_TAREA: tuple[str, ...] = ("tarea", "resumen", "hito")
TIPOS_ENLACE: tuple[str, ...] = ("fin_inicio", "inicio_inicio", "fin_fin", "inicio_fin")


@dataclass(frozen=True)
class ColoresGantt:
    """Colores de las barras de un diagrama ("#rrggbb" en minúsculas): ``tarea`` para
    las tareas sin padre, ``subtarea`` para las que tienen padre, ``resumen`` para las
    tareas resumen e ``hito`` para los hitos."""

    tarea: str
    subtarea: str
    resumen: str
    hito: str


COLORES_POR_DEFECTO = ColoresGantt(
    tarea="#3b82f6", subtarea="#0ea5e9", resumen="#059669", hito="#9333ea"
)


@dataclass(frozen=True)
class TareaGantt:
    """Tarea guardada de un diagrama; ``padre`` es el id de otra tarea del mismo
    diagrama o ``None``."""

    id: int
    texto: str
    inicio: date
    fin: date
    progreso: int
    tipo: str
    padre: int | None


@dataclass(frozen=True)
class EnlaceGantt:
    """Dependencia entre dos tareas del mismo diagrama (ids de tarea)."""

    id: int
    origen: int
    destino: int
    tipo: str


@dataclass(frozen=True)
class DiagramaGantt:
    """Diagrama con su contenido: las tareas en su orden guardado y los enlaces."""

    id: int
    nombre: str
    descripcion: str | None
    actualizado: datetime
    colores: ColoresGantt = COLORES_POR_DEFECTO
    tareas: tuple[TareaGantt, ...] = ()
    enlaces: tuple[EnlaceGantt, ...] = ()


@dataclass(frozen=True)
class ResumenDiagramaGantt:
    """Diagrama en el listado: número de tareas y la fecha mínima de inicio y máxima de
    fin de sus tareas (``None`` si no tiene)."""

    id: int
    nombre: str
    descripcion: str | None
    num_tareas: int
    inicio: date | None
    fin: date | None
    actualizado: datetime


@dataclass(frozen=True)
class TareaNueva:
    """Tarea del contenido que se va a guardar. ``clave`` la identifica dentro de la
    petición; ``padre`` es la clave de otra tarea de la misma petición o ``None``."""

    clave: str
    texto: str
    inicio: date
    fin: date
    progreso: int
    tipo: str
    padre: str | None


@dataclass(frozen=True)
class EnlaceNuevo:
    """Enlace del contenido que se va a guardar, entre claves de la misma petición."""

    origen: str
    destino: str
    tipo: str


@dataclass(frozen=True)
class ContenidoGantt:
    """Contenido completo de un diagrama: reemplaza todas sus tareas y enlaces. El orden
    de ``tareas`` es el orden guardado. Si ``colores`` es ``None`` se conservan los que
    tenía el diagrama."""

    tareas: tuple[TareaNueva, ...]
    enlaces: tuple[EnlaceNuevo, ...]
    colores: ColoresGantt | None = None


def validar_contenido(contenido: ContenidoGantt) -> None:
    """Comprueba las reglas del contenido y lanza ``ContenidoGanttInvalidoError`` con el
    primer problema encontrado: claves únicas; cada tarea empieza antes de terminar, un
    hito empieza y termina el mismo día y su padre existe; ninguna tarea es padre de sí
    misma ni hay ciclos; y los enlaces unen dos tareas distintas que existen, sin
    repetirse (mismo origen, destino y tipo)."""
    claves = [t.clave for t in contenido.tareas]
    if len(set(claves)) != len(claves):
        raise claves_repetidas()
    existentes = set(claves)
    for tarea in contenido.tareas:
        if tarea.fin < tarea.inicio:
            raise tarea_que_termina_antes_de_empezar(tarea.texto)
        if tarea.tipo == "hito" and tarea.inicio != tarea.fin:
            raise hito_de_varios_dias(tarea.texto)
        if tarea.padre is not None and tarea.padre not in existentes:
            raise padre_inexistente(tarea.texto)
    if _hay_ciclos({t.clave: t.padre for t in contenido.tareas}):
        raise padres_en_ciclo()
    vistos: set[tuple[str, str, str]] = set()
    for enlace in contenido.enlaces:
        if enlace.origen not in existentes or enlace.destino not in existentes:
            raise enlace_a_tarea_inexistente()
        if enlace.origen == enlace.destino:
            raise enlace_consigo_misma()
        identidad = (enlace.origen, enlace.destino, enlace.tipo)
        if identidad in vistos:
            raise enlaces_repetidos()
        vistos.add(identidad)


def _hay_ciclos(padres: dict[str, str | None]) -> bool:
    """Recorre hacia arriba la cadena de padres de cada tarea; las ya comprobadas no se
    vuelven a recorrer, así que el coste es lineal."""
    sin_ciclo: set[str] = set()
    for clave in padres:
        camino: set[str] = set()
        actual: str | None = clave
        while actual is not None and actual not in sin_ciclo:
            if actual in camino:
                return True
            camino.add(actual)
            actual = padres.get(actual)
        sin_ciclo |= camino
    return False


def ordenar_diagramas(diagramas: Iterable[ResumenDiagramaGantt]) -> list[ResumenDiagramaGantt]:
    """Ordena por nombre sin distinguir mayúsculas ni acentos; la grafía y, por último,
    el id desempatan."""
    return sorted(
        diagramas, key=lambda d: (clave_sin_mayusculas_ni_acentos(d.nombre), d.nombre, d.id)
    )
