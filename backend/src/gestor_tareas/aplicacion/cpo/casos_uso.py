from datetime import date
from decimal import Decimal

from gestor_tareas.aplicacion.reintentos import reintentar_si_hay_conflicto
from gestor_tareas.dominio.cpo.entidades import ConsumoDePersona, Cpo, DatosEconomicosCpo
from gestor_tareas.dominio.cpo.repositorio import RepositorioCpos


class _CasoDeUsoCpos:
    def __init__(self, repositorio: RepositorioCpos) -> None:
        self._repositorio = repositorio


class ListarCpos(_CasoDeUsoCpos):
    def ejecutar(self) -> list[Cpo]:
        return self._repositorio.listar()


class ListarCposDeServicio(_CasoDeUsoCpos):
    def ejecutar(self, id_servicio: int) -> list[Cpo]:
        return self._repositorio.listar_de_servicio(id_servicio)


class ObtenerCpo(_CasoDeUsoCpos):
    def ejecutar(self, id_cpo: int) -> Cpo:
        return self._repositorio.obtener(id_cpo)


class CrearCpo(_CasoDeUsoCpos):
    """Da de alta una CPO de un servicio con personas de ese servicio y sus datos
    económicos."""

    def ejecutar(
        self,
        codigo: str,
        horas: Decimal,
        id_servicio: int,
        ids_personas: list[int],
        economicos: DatosEconomicosCpo,
    ) -> Cpo:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.crear(codigo, horas, id_servicio, ids_personas, economicos)
        )


class ActualizarCpo(_CasoDeUsoCpos):
    """Cambia el código, las horas, las personas y los datos económicos de la CPO."""

    def ejecutar(
        self,
        id_cpo: int,
        codigo: str,
        horas: Decimal,
        ids_personas: list[int],
        economicos: DatosEconomicosCpo,
    ) -> Cpo:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.actualizar(id_cpo, codigo, horas, ids_personas, economicos)
        )


class EliminarCpo(_CasoDeUsoCpos):
    """Elimina la CPO con sus consumos."""

    def ejecutar(self, id_cpo: int) -> None:
        reintentar_si_hay_conflicto(lambda: self._repositorio.eliminar(id_cpo))


class AnadirConsumo(_CasoDeUsoCpos):
    """Registra las horas que una persona de la CPO consume en un mes. Superar las
    horas de la CPO se permite (queda excedida)."""

    def ejecutar(self, id_cpo: int, id_persona: int, mes: date, horas: Decimal) -> Cpo:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.anadir_consumo(id_cpo, id_persona, mes, horas)
        )


class CambiarConsumo(_CasoDeUsoCpos):
    def ejecutar(self, id_cpo: int, id_consumo: int, horas: Decimal) -> Cpo:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.cambiar_consumo(id_cpo, id_consumo, horas)
        )


class EliminarConsumo(_CasoDeUsoCpos):
    def ejecutar(self, id_cpo: int, id_consumo: int) -> Cpo:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.eliminar_consumo(id_cpo, id_consumo)
        )


class ListarConsumosDePersona(_CasoDeUsoCpos):
    """Histórico de consumo de una persona en todas las CPOs."""

    def ejecutar(self, id_persona: int) -> list[ConsumoDePersona]:
        return self._repositorio.consumos_de_persona(id_persona)


class ListarCposDePersona(_CasoDeUsoCpos):
    """CPOs en las que está una persona."""

    def ejecutar(self, id_persona: int) -> list[Cpo]:
        return self._repositorio.cpos_de_persona(id_persona)
