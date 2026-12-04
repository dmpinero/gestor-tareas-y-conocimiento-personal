"""Casos de uso de los diagramas de Gantt: validan el contenido antes de guardarlo,
marcan la hora de la modificación y repiten la operación entera si choca con otra
simultánea."""

from datetime import date, datetime

import pytest

from gestor_tareas.aplicacion.gantt.casos_uso import (
    ActualizarDiagrama,
    CrearDiagrama,
    EliminarDiagrama,
    ReemplazarContenidoDiagrama,
    ahora_local,
)
from gestor_tareas.dominio.excepciones import (
    ConflictoDeConcurrenciaError,
    ContenidoGanttInvalidoError,
)
from gestor_tareas.dominio.gantt.entidades import (
    ContenidoGantt,
    DiagramaGantt,
    EnlaceNuevo,
    TareaNueva,
)

_AHORA = datetime(2026, 12, 4, 9, 30, 15)


class _Repositorio:
    def __init__(self, conflictos: int = 0) -> None:
        self.llamadas: list[tuple] = []
        self._conflictos = conflictos

    def _registrar(self, *llamada: object) -> DiagramaGantt:
        self.llamadas.append(llamada)
        if self._conflictos:
            self._conflictos -= 1
            raise ConflictoDeConcurrenciaError()
        return DiagramaGantt(id=1, nombre="D", descripcion=None, actualizado=_AHORA)

    def crear(self, nombre: str, descripcion: str | None, ahora: datetime) -> DiagramaGantt:
        return self._registrar("crear", nombre, descripcion, ahora)

    def actualizar(
        self, id_diagrama: int, nombre: str, descripcion: str | None, ahora: datetime
    ) -> DiagramaGantt:
        return self._registrar("actualizar", id_diagrama, nombre, descripcion, ahora)

    def eliminar(self, id_diagrama: int) -> None:
        self._registrar("eliminar", id_diagrama)

    def reemplazar_contenido(
        self, id_diagrama: int, contenido: ContenidoGantt, ahora: datetime
    ) -> DiagramaGantt:
        return self._registrar("reemplazar", id_diagrama, contenido, ahora)


def _contenido(*enlaces: EnlaceNuevo) -> ContenidoGantt:
    tarea = TareaNueva("a", "A", date(2026, 12, 1), date(2026, 12, 2), 10, "tarea", None)
    otra = TareaNueva("b", "B", date(2026, 12, 2), date(2026, 12, 2), 0, "hito", None)
    return ContenidoGantt(tareas=(tarea, otra), enlaces=enlaces)


def test_crear_y_actualizar_marcan_la_hora_de_la_modificacion() -> None:
    repositorio = _Repositorio()

    CrearDiagrama(repositorio, lambda: _AHORA).ejecutar("Plan", "Desc")
    ActualizarDiagrama(repositorio, lambda: _AHORA).ejecutar(3, "Plan 2", None)

    assert repositorio.llamadas == [
        ("crear", "Plan", "Desc", _AHORA),
        ("actualizar", 3, "Plan 2", None, _AHORA),
    ]


def test_reemplazar_un_contenido_valido_lo_guarda_con_la_hora() -> None:
    repositorio = _Repositorio()
    contenido = _contenido(EnlaceNuevo("a", "b", "fin_inicio"))

    ReemplazarContenidoDiagrama(repositorio, lambda: _AHORA).ejecutar(5, contenido)

    assert repositorio.llamadas == [("reemplazar", 5, contenido, _AHORA)]


def test_un_contenido_invalido_no_llega_al_repositorio() -> None:
    repositorio = _Repositorio()

    with pytest.raises(ContenidoGanttInvalidoError, match="Hay enlaces repetidos."):
        ReemplazarContenidoDiagrama(repositorio).ejecutar(
            5, _contenido(EnlaceNuevo("a", "b", "fin_fin"), EnlaceNuevo("a", "b", "fin_fin"))
        )

    assert repositorio.llamadas == []


def test_reintenta_si_choca_con_otra_operacion() -> None:
    repositorio = _Repositorio(conflictos=1)

    EliminarDiagrama(repositorio).ejecutar(4)
    ReemplazarContenidoDiagrama(repositorio, lambda: _AHORA).ejecutar(4, _contenido())

    assert [ll[0] for ll in repositorio.llamadas] == ["eliminar", "eliminar", "reemplazar"]


def test_la_hora_local_va_sin_zona_ni_microsegundos() -> None:
    ahora = ahora_local()

    assert ahora.tzinfo is None
    assert ahora.microsecond == 0
