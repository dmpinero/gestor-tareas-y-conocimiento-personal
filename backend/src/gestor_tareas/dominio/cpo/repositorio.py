from datetime import date
from decimal import Decimal
from typing import Protocol

from gestor_tareas.dominio.cpo.entidades import ConsumoDePersona, Cpo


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

    def crear(self, codigo: str, horas: Decimal, id_servicio: int, ids_personas: list[int]) -> Cpo:
        """Da de alta la CPO. ``EntidadNoEncontradaError`` si el servicio o alguna
        persona no existe, ``AsociacionInvalidaError`` si alguna persona no es del
        servicio y ``NombreDuplicadoError`` si el código ya existe."""
        ...

    def actualizar(self, id_cpo: int, codigo: str, horas: Decimal, ids_personas: list[int]) -> Cpo:
        """Cambia código, horas y personas (el servicio no cambia). Además de los errores
        del alta, ``EntidadConDependenciasError`` si se quita a una persona con consumos
        en la CPO."""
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
        """Histórico de consumo de la persona en el orden de
        ``ordenar_consumos_de_persona``. ``EntidadNoEncontradaError`` si no existe."""
        ...
