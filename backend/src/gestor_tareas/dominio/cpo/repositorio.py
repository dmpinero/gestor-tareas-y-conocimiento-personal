from datetime import date
from decimal import Decimal
from typing import Protocol

from gestor_tareas.dominio.cpo.entidades import (
    ConsumoDePersona,
    ConsumoPendiente,
    Cpo,
    DatosEconomicosCpo,
)


class RepositorioCpos(Protocol):
    """Puerto de persistencia de las CPOs y sus consumos. Cada operación de escritura
    confirma su transacción y devuelve la CPO tal como queda guardada."""

    def listar(self) -> list[Cpo]:
        """Todas las CPOs en el orden de ``ordenar_cpos``."""
        ...

    def listar_de_servicio(self, id_servicio: int) -> list[Cpo]:
        """Las CPOs del servicio, por código. ``EntidadNoEncontradaError`` si el servicio
        no existe."""
        ...

    def obtener(self, id_cpo: int) -> Cpo:
        """``EntidadNoEncontradaError`` si no existe."""
        ...

    def crear(
        self,
        codigo: str,
        horas: Decimal,
        id_servicio: int,
        ids_personas: list[int],
        economicos: DatosEconomicosCpo,
    ) -> Cpo:
        """Da de alta la CPO con sus datos económicos. ``EntidadNoEncontradaError`` si el
        servicio o alguna persona no existe, ``AsociacionInvalidaError`` si alguna
        persona no es del servicio y ``NombreDuplicadoError`` si el código ya existe."""
        ...

    def actualizar(
        self,
        id_cpo: int,
        codigo: str,
        horas: Decimal,
        ids_personas: list[int],
        economicos: DatosEconomicosCpo,
    ) -> Cpo:
        """Cambia código, horas, personas y datos económicos (el servicio no cambia).
        Además de los errores del alta, ``EntidadConDependenciasError`` si se quita a una
        persona con consumos en la CPO."""
        ...

    def eliminar(self, id_cpo: int) -> None:
        """Borra la CPO con sus consumos. ``EntidadNoEncontradaError`` si no existe."""
        ...

    def anadir_consumo(self, id_cpo: int, id_persona: int, mes: date, horas: Decimal) -> Cpo:
        """``EntidadNoEncontradaError`` si la CPO no existe, ``AsociacionInvalidaError``
        si la persona no es de la CPO y ``NombreDuplicadoError`` si ya hay un consumo de
        esa persona en ese mes para la CPO."""
        ...

    def cambiar_consumo(self, id_cpo: int, id_consumo: int, horas: Decimal) -> Cpo:
        """``EntidadNoEncontradaError`` si la CPO no existe o el consumo no es suyo."""
        ...

    def eliminar_consumo(self, id_cpo: int, id_consumo: int) -> Cpo:
        """``EntidadNoEncontradaError`` si la CPO no existe o el consumo no es suyo."""
        ...

    def consumos_de_persona(self, id_persona: int) -> list[ConsumoDePersona]:
        """Histórico de consumo de la persona (de CPOs y pendientes de CPO) en el orden
        de ``ordenar_consumos_de_persona``. ``EntidadNoEncontradaError`` si no existe."""
        ...

    def cpos_de_persona(self, id_persona: int) -> list[Cpo]:
        """Las CPOs en las que está la persona, en el orden de ``ordenar_cpos``.
        ``EntidadNoEncontradaError`` si no existe."""
        ...


class RepositorioConsumosPendientes(Protocol):
    """Puerto de persistencia de las horas pendientes de CPO de cada servicio. Cada
    operación de escritura confirma su transacción."""

    def listar(self, id_servicio: int) -> list[ConsumoPendiente]:
        """Los pendientes del servicio en el orden de ``ordenar_consumos_pendientes``.
        ``EntidadNoEncontradaError`` si el servicio no existe."""
        ...

    def crear(
        self, id_servicio: int, id_persona: int, mes: date, horas: Decimal
    ) -> ConsumoPendiente:
        """``EntidadNoEncontradaError`` si el servicio no existe,
        ``AsociacionInvalidaError`` si la persona no es del servicio (o no existe) y
        ``NombreDuplicadoError`` si ya hay un pendiente de esa persona en ese mes."""
        ...

    def cambiar(self, id_servicio: int, id_pendiente: int, horas: Decimal) -> ConsumoPendiente:
        """``EntidadNoEncontradaError`` si el pendiente no existe o es de otro servicio."""
        ...

    def eliminar(self, id_servicio: int, id_pendiente: int) -> None:
        """``EntidadNoEncontradaError`` si el pendiente no existe o es de otro servicio."""
        ...

    def asignar(self, id_servicio: int, id_pendiente: int, id_cpo: int) -> Cpo:
        """Crea en la CPO el consumo del pendiente (misma persona, mes y horas) y borra el
        pendiente en una transacción; devuelve la CPO. ``EntidadNoEncontradaError`` si el
        pendiente o la CPO no existen o son de otro servicio, y los errores de
        ``RepositorioCpos.anadir_consumo`` (el pendiente se conserva)."""
        ...
