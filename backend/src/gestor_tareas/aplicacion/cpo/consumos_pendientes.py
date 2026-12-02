from datetime import date
from decimal import Decimal

from gestor_tareas.aplicacion.reintentos import reintentar_si_hay_conflicto
from gestor_tareas.dominio.cpo.entidades import ConsumoPendiente, Cpo
from gestor_tareas.dominio.cpo.repositorio import RepositorioConsumosPendientes


class _CasoDeUsoPendientes:
    def __init__(self, repositorio: RepositorioConsumosPendientes) -> None:
        self._repositorio = repositorio


class ListarConsumosPendientes(_CasoDeUsoPendientes):
    """Horas pendientes de CPO de un servicio."""

    def ejecutar(self, id_servicio: int) -> list[ConsumoPendiente]:
        return self._repositorio.listar(id_servicio)


class CrearConsumoPendiente(_CasoDeUsoPendientes):
    """Registra las horas de un mes de una persona del servicio que aún no tienen
    CPO."""

    def ejecutar(
        self, id_servicio: int, id_persona: int, mes: date, horas: Decimal
    ) -> ConsumoPendiente:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.crear(id_servicio, id_persona, mes, horas)
        )


class CambiarConsumoPendiente(_CasoDeUsoPendientes):
    def ejecutar(self, id_servicio: int, id_pendiente: int, horas: Decimal) -> ConsumoPendiente:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.cambiar(id_servicio, id_pendiente, horas)
        )


class EliminarConsumoPendiente(_CasoDeUsoPendientes):
    def ejecutar(self, id_servicio: int, id_pendiente: int) -> None:
        reintentar_si_hay_conflicto(lambda: self._repositorio.eliminar(id_servicio, id_pendiente))


class AsignarConsumoPendiente(_CasoDeUsoPendientes):
    """Pasa las horas pendientes a un consumo de una CPO del servicio (misma persona,
    mes y horas) y borra el pendiente, todo o nada."""

    def ejecutar(self, id_servicio: int, id_pendiente: int, id_cpo: int) -> Cpo:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.asignar(id_servicio, id_pendiente, id_cpo)
        )
