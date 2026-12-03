"""Casos de uso de las CPOs, de las personas de los servicios y de la gestión de
personas: delegan en el repositorio y repiten la operación entera si choca con otra
simultánea."""

from datetime import date
from decimal import Decimal

import pytest

from gestor_tareas.aplicacion.cpo.casos_uso import (
    ActualizarCpo,
    AnadirConsumo,
    CambiarConsumo,
    CrearCpo,
    EliminarConsumo,
    EliminarCpo,
    ListarConsumosDePersona,
    ListarCpos,
    ListarCposDePersona,
    ListarCposDeServicio,
    ObtenerCpo,
)
from gestor_tareas.aplicacion.cpo.consumos_pendientes import (
    AsignarConsumoPendiente,
    CambiarConsumoPendiente,
    CrearConsumoPendiente,
    EliminarConsumoPendiente,
    ListarConsumosPendientes,
)
from gestor_tareas.aplicacion.persona.casos_uso import (
    CrearPersona,
    EliminarPersona,
    RenombrarPersona,
)
from gestor_tareas.aplicacion.servicio.casos_uso import (
    AsignarPersonasAServicio,
    ListarPersonasDeServicio,
)
from gestor_tareas.dominio.cpo.entidades import DatosEconomicosCpo
from gestor_tareas.dominio.excepciones import ConflictoDeConcurrenciaError


class _RepositorioQueAnota:
    """Doble que anota cada llamada y falla con un conflicto las primeras veces."""

    def __init__(self, conflictos: int = 0) -> None:
        self.llamadas: list[tuple] = []
        self._conflictos = conflictos

    def __getattr__(self, nombre: str):
        def metodo(*argumentos: object) -> tuple:
            self.llamadas.append((nombre, *argumentos))
            if self._conflictos:
                self._conflictos -= 1
                raise ConflictoDeConcurrenciaError()
            return (nombre, *argumentos)

        return metodo


_MES = date(2026, 11, 1)
_HORAS = Decimal("1.5")
_ECONOMICOS = DatosEconomicosCpo(descripcion="D", tarifa=Decimal(50))

_ESCRITURAS = [
    (
        CrearCpo,
        ("C", _HORAS, 1, [2], _ECONOMICOS),
        ("crear", "C", _HORAS, 1, [2], _ECONOMICOS),
    ),
    (
        ActualizarCpo,
        (1, "C", _HORAS, [2], _ECONOMICOS),
        ("actualizar", 1, "C", _HORAS, [2], _ECONOMICOS),
    ),
    (EliminarCpo, (1,), ("eliminar", 1)),
    (AnadirConsumo, (1, 2, _MES, _HORAS), ("anadir_consumo", 1, 2, _MES, _HORAS)),
    (CambiarConsumo, (1, 3, _HORAS), ("cambiar_consumo", 1, 3, _HORAS)),
    (EliminarConsumo, (1, 3), ("eliminar_consumo", 1, 3)),
    (CrearPersona, ("Ana",), ("crear", "Ana")),
    (RenombrarPersona, (1, "Ana"), ("renombrar", 1, "Ana")),
    (EliminarPersona, (1,), ("eliminar", 1)),
    (AsignarPersonasAServicio, (1, [2, 3]), ("asignar_personas", 1, [2, 3])),
    (CrearConsumoPendiente, (1, 2, _MES, _HORAS), ("crear", 1, 2, _MES, _HORAS)),
    (CambiarConsumoPendiente, (1, 3, _HORAS), ("cambiar", 1, 3, _HORAS)),
    (EliminarConsumoPendiente, (1, 3), ("eliminar", 1, 3)),
    (AsignarConsumoPendiente, (1, 3, 4), ("asignar", 1, 3, 4)),
]

_LECTURAS = [
    (ListarCpos, (), ("listar",)),
    (ListarCposDeServicio, (1,), ("listar_de_servicio", 1)),
    (ObtenerCpo, (1,), ("obtener", 1)),
    (ListarConsumosDePersona, (1,), ("consumos_de_persona", 1)),
    (ListarCposDePersona, (1,), ("cpos_de_persona", 1)),
    (ListarConsumosPendientes, (1,), ("listar", 1)),
    (ListarPersonasDeServicio, (1,), ("personas", 1)),
]


@pytest.mark.parametrize(("caso", "argumentos", "llamada"), _ESCRITURAS + _LECTURAS)
def test_delega_en_el_repositorio(caso: type, argumentos: tuple, llamada: tuple) -> None:
    repositorio = _RepositorioQueAnota()

    resultado = caso(repositorio).ejecutar(*argumentos)

    assert repositorio.llamadas == [llamada]
    if llamada[0] not in ("eliminar",):
        assert resultado == llamada


@pytest.mark.parametrize(("caso", "argumentos", "llamada"), _ESCRITURAS)
def test_las_escrituras_se_repiten_si_chocan_con_otra_simultanea(
    caso: type, argumentos: tuple, llamada: tuple
) -> None:
    repositorio = _RepositorioQueAnota(conflictos=2)

    caso(repositorio).ejecutar(*argumentos)

    assert repositorio.llamadas == [llamada] * 3
