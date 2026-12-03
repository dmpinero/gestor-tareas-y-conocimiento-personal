"""Migración de los datos económicos de las CPOs y las horas pendientes de CPO: añade a
`cpos` descripción, tarifa, facturado y observaciones y crea `consumos_pendientes` sin
cambiar ningún dato existente, y se deshace quitándolos."""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from alembic import command
from gestor_tareas.infraestructura.persistencia.sesion import FabricaSesiones
from tests.integracion.tablas import vaciar_tablas

_RAIZ = Path(__file__).resolve().parents[2]
_REVISION = "b6e4a2d8f1c3"
_ANTERIOR = "d1f8b3a7c9e4"
_COLUMNAS_NUEVAS = {"descripcion", "tarifa", "facturado", "observaciones"}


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


def _todas(sql: str) -> list[tuple]:
    return _sesion_y_cerrar(lambda sesion: [tuple(f) for f in sesion.execute(text(sql)).all()])


def _preparar_datos() -> None:
    """Un servicio con una persona, una CPO con su persona y un consumo, en el esquema
    anterior (las tablas se vacían antes de bajar a él)."""
    _ejecutar("INSERT INTO personas (nombre) VALUES ('Bea')")
    _ejecutar("INSERT INTO servicios (cliente, nombre) VALUES ('Acme', 'Web')")
    servicio = _escalar("SELECT id FROM servicios")
    bea = _escalar("SELECT id FROM personas")
    _ejecutar(f"INSERT INTO servicio_personas VALUES ({servicio}, {bea})")
    _ejecutar(f"INSERT INTO cpos (codigo, horas, servicio_id) VALUES ('CPO-1', 10, {servicio})")
    cpo = _escalar("SELECT id FROM cpos")
    _ejecutar(f"INSERT INTO cpo_personas VALUES ({cpo}, {bea})")
    _ejecutar(
        "INSERT INTO consumos_cpo (cpo_id, persona_id, mes, horas) "
        f"VALUES ({cpo}, {bea}, '2026-11-01', 2.5)"
    )


def _foto() -> dict:
    def foto(sesion) -> dict:
        inspector = inspect(sesion.connection())
        return {
            "tablas": set(inspector.get_table_names()),
            "columnas_cpos": {c["name"] for c in inspector.get_columns("cpos")},
            "cpos": [
                tuple(f)
                for f in sesion.execute(text("SELECT id, codigo, horas, servicio_id FROM cpos"))
            ],
            "consumos": sesion.execute(text("SELECT * FROM consumos_cpo")).all(),
            "personas": sesion.execute(text("SELECT * FROM personas")).all(),
            "servicios": sesion.execute(text("SELECT * FROM servicios")).all(),
            "servicio_personas": sesion.execute(text("SELECT * FROM servicio_personas")).all(),
            "cpo_personas": sesion.execute(text("SELECT * FROM cpo_personas")).all(),
            "revision": sesion.scalar(text("SELECT version_num FROM alembic_version")),
        }

    return _sesion_y_cerrar(foto)


_SIN_CAMBIOS = ("cpos", "consumos", "personas", "servicios", "servicio_personas", "cpo_personas")


def test_la_migracion_anade_los_datos_economicos_y_los_pendientes_y_se_deshace() -> None:
    _sesion_y_cerrar(vaciar_tablas)
    command.downgrade(_alembic(), _ANTERIOR)
    try:
        _preparar_datos()
        antes = _foto()
        assert "consumos_pendientes" not in antes["tablas"]
        assert not antes["columnas_cpos"] & _COLUMNAS_NUEVAS

        command.upgrade(_alembic(), _REVISION)

        despues = _foto()
        assert despues["tablas"] == antes["tablas"] | {"consumos_pendientes"}
        assert despues["columnas_cpos"] == antes["columnas_cpos"] | _COLUMNAS_NUEVAS
        for clave in _SIN_CAMBIOS:
            assert despues[clave] == antes[clave]
        assert despues["revision"] == _REVISION
        # Las CPOs existentes quedan sin tarifa ni textos y con 0 facturado.
        assert _todas("SELECT descripcion, tarifa, facturado, observaciones FROM cpos") == [
            (None, None, 0, None)
        ]

        servicio = _escalar("SELECT id FROM servicios")
        bea = _escalar("SELECT id FROM personas")
        _ejecutar(
            "UPDATE cpos SET descripcion = REPEAT('d', 500), tarifa = 9999.99, "
            "facturado = 99999999.99, observaciones = REPEAT('o', 2000)"
        )
        assert [str(v) for v in _todas("SELECT tarifa, facturado FROM cpos")[0]] == [
            "9999.99",
            "99999999.99",
        ]
        with pytest.raises(IntegrityError):
            _ejecutar("UPDATE cpos SET facturado = NULL")
        _ejecutar(
            "INSERT INTO consumos_pendientes (servicio_id, persona_id, mes, horas) "
            f"VALUES ({servicio}, {bea}, '2026-11-01', 9999.99)"
        )
        assert str(_escalar("SELECT horas FROM consumos_pendientes")) == "9999.99"
        # Uno por servicio, persona y mes.
        with pytest.raises(IntegrityError):
            _ejecutar(
                "INSERT INTO consumos_pendientes (servicio_id, persona_id, mes, horas) "
                f"VALUES ({servicio}, {bea}, '2026-11-01', 1)"
            )
        # El servicio y la persona con pendientes no se pueden borrar (RESTRICT).
        _ejecutar("DELETE FROM consumos_cpo")
        _ejecutar("DELETE FROM cpo_personas")
        _ejecutar("DELETE FROM cpos")
        _ejecutar("DELETE FROM servicio_personas")
        with pytest.raises(IntegrityError):
            _ejecutar(f"DELETE FROM servicios WHERE id = {servicio}")
        with pytest.raises(IntegrityError):
            _ejecutar(f"DELETE FROM personas WHERE id = {bea}")

        command.downgrade(_alembic(), _ANTERIOR)

        final = _foto()
        assert final["tablas"] == antes["tablas"]
        assert final["columnas_cpos"] == antes["columnas_cpos"]
        for clave in ("personas", "servicios", "revision"):
            assert final[clave] == antes[clave]
    finally:
        command.upgrade(_alembic(), "head")
