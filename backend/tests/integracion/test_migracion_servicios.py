"""Migración de los servicios: crea la tabla `servicios` (cliente y nombre de hasta
200 caracteres, con el par único sin distinguir mayúsculas) sin cambiar ningún otro
dato, y se deshace borrándola."""

from datetime import datetime
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from gestor_tareas.infraestructura.persistencia.modelos import (
    CodigoServicioModelo,
    EtiquetaModelo,
    TareaModelo,
)
from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from tests.integracion.tablas import vaciar_tablas

_RAIZ = Path(__file__).resolve().parents[2]
_REVISION = "c4e7a1f9d2b6"
_ANTERIOR = "b7e2c9d4f1a6"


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


def _preparar_datos() -> None:
    def preparar(sesion) -> None:
        vaciar_tablas(sesion)
        sesion.add(
            TareaModelo(
                nombre="Tarea",
                descripcion="d",
                fecha_creacion=datetime(2026, 12, 1, 9),
                prioridad=1,
                etiquetas=[EtiquetaModelo(nombre="Casa")],
            )
        )
        sesion.add(CodigoServicioModelo(nombre="AXAS0024"))
        sesion.commit()

    _sesion_y_cerrar(preparar)


def _foto() -> dict:
    def foto(sesion) -> dict:
        return {
            "tablas": set(inspect(sesion.connection()).get_table_names()),
            "tareas": [tuple(f) for f in sesion.execute(text("SELECT * FROM tareas")).all()],
            "etiquetas": sesion.execute(text("SELECT * FROM tarea_etiquetas")).all(),
            "codigos": sesion.execute(text("SELECT * FROM codigos_servicio")).all(),
            "revision": sesion.scalar(text("SELECT version_num FROM alembic_version")),
        }

    return _sesion_y_cerrar(foto)


def _ejecutar(sql: str) -> None:
    def ejecutar(sesion) -> None:
        sesion.execute(text(sql))
        sesion.commit()

    _sesion_y_cerrar(ejecutar)


def test_la_migracion_crea_los_servicios_sin_cambiar_los_datos_y_se_deshace() -> None:
    _preparar_datos()
    command.downgrade(_alembic(), _ANTERIOR)
    try:
        antes = _foto()
        assert "servicios" not in antes["tablas"]
        assert len(antes["tareas"]) == 1

        command.upgrade(_alembic(), _REVISION)

        despues = _foto()
        assert despues["tablas"] == antes["tablas"] | {"servicios"}
        for clave in ("tareas", "etiquetas", "codigos"):
            assert despues[clave] == antes[clave]
        assert despues["revision"] == _REVISION

        def columnas(sesion) -> list[tuple]:
            return [
                tuple(f)
                for f in sesion.execute(
                    text(
                        "SELECT COLUMN_NAME, CHARACTER_SET_NAME, CHARACTER_MAXIMUM_LENGTH, "
                        "IS_NULLABLE FROM information_schema.COLUMNS "
                        "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'servicios' "
                        "AND COLUMN_NAME IN ('cliente', 'nombre') ORDER BY COLUMN_NAME"
                    )
                ).all()
            ]

        assert _sesion_y_cerrar(columnas) == [
            ("cliente", "utf8mb4", 200, "NO"),
            ("nombre", "utf8mb4", 200, "NO"),
        ]

        # La base de datos impide repetir el par cliente y nombre (sin distinguir
        # mayúsculas), pero no el cliente ni el nombre por separado.
        _ejecutar("INSERT INTO servicios (cliente, nombre) VALUES ('Acme', 'Web')")
        _ejecutar("INSERT INTO servicios (cliente, nombre) VALUES ('Acme', 'Soporte')")
        _ejecutar("INSERT INTO servicios (cliente, nombre) VALUES ('Beta', 'Web')")
        with pytest.raises(IntegrityError):
            _ejecutar("INSERT INTO servicios (cliente, nombre) VALUES ('ACME', 'web')")

        command.downgrade(_alembic(), _ANTERIOR)

        assert _foto() == antes
    finally:
        command.upgrade(_alembic(), "head")
