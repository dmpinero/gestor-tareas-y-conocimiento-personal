"""Migración de las personas de los servicios y las CPOs: crea `servicio_personas`,
`cpos`, `cpo_personas` y `consumos_cpo` sin cambiar ningún dato existente, y se deshace
borrándolas."""

from datetime import datetime
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from gestor_tareas.infraestructura.persistencia.modelos import (
    PersonaModelo,
    ServicioModelo,
    TareaModelo,
)
from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from tests.integracion.tablas import vaciar_tablas

_RAIZ = Path(__file__).resolve().parents[2]
_REVISION = "d1f8b3a7c9e4"
_ANTERIOR = "c4e7a1f9d2b6"
_TABLAS_NUEVAS = {"servicio_personas", "cpos", "cpo_personas", "consumos_cpo"}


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
                asignados=[PersonaModelo(nombre="Ana")],
            )
        )
        sesion.add(PersonaModelo(nombre="Bea"))
        sesion.add(ServicioModelo(cliente="Acme", nombre="Web"))
        sesion.commit()

    _sesion_y_cerrar(preparar)


def _foto() -> dict:
    def foto(sesion) -> dict:
        return {
            "tablas": set(inspect(sesion.connection()).get_table_names()),
            "tareas": [tuple(f) for f in sesion.execute(text("SELECT * FROM tareas")).all()],
            "asignados": sesion.execute(text("SELECT * FROM tarea_personas")).all(),
            "personas": sesion.execute(text("SELECT * FROM personas ORDER BY id")).all(),
            "servicios": sesion.execute(text("SELECT * FROM servicios")).all(),
            "revision": sesion.scalar(text("SELECT version_num FROM alembic_version")),
        }

    return _sesion_y_cerrar(foto)


def _ejecutar(sql: str) -> None:
    def ejecutar(sesion) -> None:
        sesion.execute(text(sql))
        sesion.commit()

    _sesion_y_cerrar(ejecutar)


def _escalar(sql: str):
    return _sesion_y_cerrar(lambda sesion: sesion.scalar(text(sql)))


def test_la_migracion_crea_las_cpos_sin_cambiar_los_datos_y_se_deshace() -> None:
    _preparar_datos()
    command.downgrade(_alembic(), _ANTERIOR)
    try:
        antes = _foto()
        assert not antes["tablas"] & _TABLAS_NUEVAS
        assert len(antes["personas"]) == 2

        command.upgrade(_alembic(), _REVISION)

        despues = _foto()
        assert despues["tablas"] == antes["tablas"] | _TABLAS_NUEVAS
        for clave in ("tareas", "asignados", "personas", "servicios"):
            assert despues[clave] == antes[clave]
        assert despues["revision"] == _REVISION

        servicio = _escalar("SELECT id FROM servicios")
        ana = _escalar("SELECT id FROM personas WHERE nombre = 'Ana'")
        bea = _escalar("SELECT id FROM personas WHERE nombre = 'Bea'")
        _ejecutar(f"INSERT INTO servicio_personas VALUES ({servicio}, {bea})")
        _ejecutar(
            f"INSERT INTO cpos (codigo, horas, servicio_id) VALUES ('CPO-1', 99999.99, {servicio})"
        )
        cpo = _escalar("SELECT id FROM cpos")
        assert str(_escalar("SELECT horas FROM cpos")) == "99999.99"
        _ejecutar(f"INSERT INTO cpo_personas VALUES ({cpo}, {bea})")
        _ejecutar(
            "INSERT INTO consumos_cpo (cpo_id, persona_id, mes, horas) "
            f"VALUES ({cpo}, {bea}, '2026-11-01', 9999.99)"
        )

        # El código es único sin distinguir mayúsculas.
        with pytest.raises(IntegrityError):
            _ejecutar(
                f"INSERT INTO cpos (codigo, horas, servicio_id) VALUES ('cpo-1', 1, {servicio})"
            )
        # Un consumo por CPO, persona y mes.
        with pytest.raises(IntegrityError):
            _ejecutar(
                "INSERT INTO consumos_cpo (cpo_id, persona_id, mes, horas) "
                f"VALUES ({cpo}, {bea}, '2026-11-01', 1)"
            )
        # Las personas y los servicios usados no se pueden borrar (RESTRICT).
        with pytest.raises(IntegrityError):
            _ejecutar(f"DELETE FROM personas WHERE id = {bea}")
        with pytest.raises(IntegrityError):
            _ejecutar(f"DELETE FROM servicios WHERE id = {servicio}")
        # Borrar la CPO borra sus personas y consumos (CASCADE).
        _ejecutar(f"DELETE FROM cpos WHERE id = {cpo}")
        assert _escalar("SELECT COUNT(*) FROM cpo_personas") == 0
        assert _escalar("SELECT COUNT(*) FROM consumos_cpo") == 0
        # Borrar el servicio borra sus asociaciones con personas (CASCADE).
        _ejecutar(f"DELETE FROM servicios WHERE id = {servicio}")
        assert _escalar("SELECT COUNT(*) FROM servicio_personas") == 0
        assert ana is not None

        _ejecutar("INSERT INTO servicios (cliente, nombre) VALUES ('Acme', 'Web')")
        command.downgrade(_alembic(), _ANTERIOR)

        final = _foto()
        assert final["tablas"] == antes["tablas"]
        for clave in ("tareas", "asignados", "personas", "revision"):
            assert final[clave] == antes[clave]
    finally:
        command.upgrade(_alembic(), "head")
