"""Migración de los diagramas de Gantt: crea `gantt_diagramas`, `gantt_tareas` y
`gantt_enlaces` sin cambiar ningún dato existente, y se deshace borrándolas."""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError, OperationalError

from alembic import command
from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from tests.integracion.tablas import vaciar_tablas

_RAIZ = Path(__file__).resolve().parents[2]
_REVISION = "f5d1b8e3a7c2"
_ANTERIOR = "b6e4a2d8f1c3"
_TABLAS_NUEVAS = {"gantt_diagramas", "gantt_tareas", "gantt_enlaces"}


def _alembic() -> Config:
    configuracion = Config()
    configuracion.set_main_option("script_location", str(_RAIZ / "alembic"))
    return configuracion


def _sesion_y_cerrar(funcion):
    sesion = FabricaSesiones()
    try:
        return funcion(sesion)
    finally:
        sesion.close()


def _ejecutar(sql: str) -> None:
    def ejecutar(sesion) -> None:
        sesion.execute(text(sql))
        sesion.commit()

    _sesion_y_cerrar(ejecutar)


def _escalar(sql: str):
    return _sesion_y_cerrar(lambda sesion: sesion.scalar(text(sql)))


def _foto() -> dict:
    def foto(sesion) -> dict:
        inspector = inspect(sesion.connection())
        return {
            "tablas": set(inspector.get_table_names()),
            "personas": sesion.execute(text("SELECT * FROM personas")).all(),
            "servicios": sesion.execute(text("SELECT * FROM servicios")).all(),
            "revision": sesion.scalar(text("SELECT version_num FROM alembic_version")),
        }

    return _sesion_y_cerrar(foto)


def _tarea(diagrama: int, texto: str, padre: str = "NULL", tipo: str = "tarea") -> int:
    _ejecutar(
        "INSERT INTO gantt_tareas (diagrama_id, padre_id, orden, texto, inicio, fin, progreso, "
        f"tipo) VALUES ({diagrama}, {padre}, 0, '{texto}', '2026-12-01', '2026-12-02', 50, "
        f"'{tipo}')"
    )
    return _escalar(f"SELECT id FROM gantt_tareas WHERE texto = '{texto}'")


def test_la_migracion_crea_los_diagramas_de_gantt_y_se_deshace() -> None:
    _sesion_y_cerrar(vaciar_tablas)
    command.downgrade(_alembic(), _ANTERIOR)
    try:
        _ejecutar("INSERT INTO personas (nombre) VALUES ('Bea')")
        _ejecutar("INSERT INTO servicios (cliente, nombre) VALUES ('Acme', 'Web')")
        antes = _foto()
        assert not antes["tablas"] & _TABLAS_NUEVAS

        command.upgrade(_alembic(), _REVISION)

        despues = _foto()
        assert despues["tablas"] == antes["tablas"] | _TABLAS_NUEVAS
        assert (despues["personas"], despues["servicios"]) == (
            antes["personas"],
            antes["servicios"],
        )
        assert despues["revision"] == _REVISION

        _ejecutar(
            "INSERT INTO gantt_diagramas (nombre, descripcion, actualizado) "
            "VALUES ('Plan', REPEAT('d', 1000), '2026-12-04 10:00:00')"
        )
        diagrama = _escalar("SELECT id FROM gantt_diagramas")
        # Colores por defecto de tareas, subtareas, tareas resumen e hitos.
        assert _sesion_y_cerrar(
            lambda sesion: sesion.execute(
                text(
                    "SELECT color_tarea, color_subtarea, color_resumen, color_hito "
                    "FROM gantt_diagramas"
                )
            ).one()
        ) == ("#3b82f6", "#0ea5e9", "#059669", "#9333ea")
        # Nombre único sin distinguir mayúsculas.
        with pytest.raises(IntegrityError):
            _ejecutar(
                "INSERT INTO gantt_diagramas (nombre, actualizado) "
                "VALUES ('PLAN', '2026-12-04 10:00:00')"
            )
        padre = _tarea(diagrama, "padre", tipo="resumen")
        hija = _tarea(diagrama, "hija", padre=str(padre))
        otra = _tarea(diagrama, "otra", tipo="hito")
        with pytest.raises(OperationalError):  # CHECK del tipo (3819)
            _tarea(diagrama, "mala", tipo="fase")
        _ejecutar(
            "INSERT INTO gantt_enlaces (diagrama_id, origen_id, destino_id, tipo) "
            f"VALUES ({diagrama}, {hija}, {otra}, 'fin_inicio')"
        )
        with pytest.raises(IntegrityError):  # único por origen, destino y tipo
            _ejecutar(
                "INSERT INTO gantt_enlaces (diagrama_id, origen_id, destino_id, tipo) "
                f"VALUES ({diagrama}, {hija}, {otra}, 'fin_inicio')"
            )
        with pytest.raises(OperationalError):  # CHECK del tipo del enlace
            _ejecutar(
                "INSERT INTO gantt_enlaces (diagrama_id, origen_id, destino_id, tipo) "
                f"VALUES ({diagrama}, {hija}, {otra}, 'otro')"
            )
        # Borrar el padre borra la hija y su enlace (CASCADE).
        _ejecutar(f"DELETE FROM gantt_tareas WHERE id = {padre}")
        assert _escalar("SELECT COUNT(*) FROM gantt_tareas") == 1
        assert _escalar("SELECT COUNT(*) FROM gantt_enlaces") == 0
        # Borrar el diagrama borra sus tareas (CASCADE).
        _ejecutar(f"DELETE FROM gantt_diagramas WHERE id = {diagrama}")
        assert _escalar("SELECT COUNT(*) FROM gantt_tareas") == 0

        command.downgrade(_alembic(), _ANTERIOR)

        final = _foto()
        assert final == antes
    finally:
        command.upgrade(_alembic(), "head")
