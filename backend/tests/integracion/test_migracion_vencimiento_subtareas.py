"""Migración de la fecha de vencimiento de las subtareas: añade a ``subtareas`` la
columna ``fecha_vencimiento`` (DATETIME NULL), con las filas existentes a NULL; se
deshace quitando solo esa columna."""

from datetime import datetime
from pathlib import Path

from alembic.config import Config
from sqlalchemy import inspect, text

from alembic import command
from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from tests.integracion.tablas import vaciar_tablas

_RAIZ = Path(__file__).resolve().parents[2]
_REVISION = "b7e2c9d4f1a6"
_ANTERIOR = "a3d8f5c2e7b9"
_ULTIMA = "c4e7a1f9d2b6"


def _alembic() -> Config:
    # Sin el alembic.ini: su configuración de logs desactivaría los registradores
    # que ya existen en el proceso de los tests. env.py toma la URL de la aplicación.
    configuracion = Config()
    configuracion.set_main_option("script_location", str(_RAIZ / "alembic"))
    return configuracion


def _ejecutar(sql: str, **parametros: object) -> int | None:
    sesion = FabricaSesiones()
    try:
        resultado = sesion.execute(text(sql), parametros)
        sesion.commit()
        return resultado.lastrowid
    finally:
        sesion.close()


def _estado() -> tuple[dict | None, list[tuple], str]:
    """(la columna fecha_vencimiento o None, las subtareas, la revisión actual)."""
    sesion = FabricaSesiones()
    try:
        columnas = {c["name"]: c for c in inspect(sesion.connection()).get_columns("subtareas")}
        subtareas = sesion.execute(
            text("SELECT id, tarea_id, nombre, resuelta FROM subtareas ORDER BY id")
        ).all()
        revision = sesion.scalar(text("SELECT version_num FROM alembic_version"))
        return columnas.get("fecha_vencimiento"), [tuple(s) for s in subtareas], revision
    finally:
        sesion.close()


def _vaciar() -> None:
    sesion = FabricaSesiones()
    try:
        vaciar_tablas(sesion)
    finally:
        sesion.close()


def _tarea_con_subtareas(*nombres: str) -> int:
    id_tarea = _ejecutar(
        "INSERT INTO tareas (nombre, descripcion, fecha_creacion) "
        "VALUES ('T', 'd', '2026-11-10 09:00:00')"
    )
    assert id_tarea is not None
    for nombre in nombres:
        _ejecutar("INSERT INTO subtareas (tarea_id, nombre) VALUES (:t, :n)", t=id_tarea, n=nombre)
    return id_tarea


def test_la_migracion_anade_la_columna_nula_y_deja_las_subtareas_sin_fecha() -> None:
    _vaciar()
    command.downgrade(_alembic(), _ANTERIOR)
    try:
        assert _estado()[0] is None
        _tarea_con_subtareas("Embalar", "Limpiar")
        _, subtareas, _ = _estado()
    except BaseException:
        command.upgrade(_alembic(), "head")
        raise

    command.upgrade(_alembic(), "head")

    columna, despues, revision = _estado()
    assert revision == _ULTIMA
    assert columna is not None
    assert columna["nullable"] is True
    assert str(columna["type"]).upper() == "DATETIME"
    assert despues == subtareas
    filas = _ejecutar_lectura("SELECT fecha_vencimiento FROM subtareas ORDER BY id")
    assert filas == [(None,), (None,)]


def _ejecutar_lectura(sql: str) -> list[tuple]:
    sesion = FabricaSesiones()
    try:
        return [tuple(f) for f in sesion.execute(text(sql)).all()]
    finally:
        sesion.close()


def test_deshacer_la_migracion_quita_solo_la_columna() -> None:
    _vaciar()
    id_tarea = _tarea_con_subtareas("Embalar", "Limpiar")
    _ejecutar(
        "UPDATE subtareas SET fecha_vencimiento = :f WHERE nombre = 'Embalar'",
        f=datetime(2026, 12, 5, 18),
    )
    _, subtareas, revision = _estado()
    assert revision == _ULTIMA

    try:
        command.downgrade(_alembic(), _ANTERIOR)
        assert _estado() == (None, subtareas, _ANTERIOR)
    finally:
        command.upgrade(_alembic(), "head")

    # Al volver a aplicarla, las subtareas quedan sin fecha.
    assert _ejecutar_lectura(
        f"SELECT fecha_vencimiento FROM subtareas WHERE tarea_id = {id_tarea} ORDER BY id"
    ) == [(None,), (None,)]
