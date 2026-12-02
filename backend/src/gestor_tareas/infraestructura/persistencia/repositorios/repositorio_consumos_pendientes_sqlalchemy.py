from collections.abc import Callable
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from gestor_tareas.dominio.cpo.entidades import (
    ConsumoPendiente,
    Cpo,
    ordenar_consumos_pendientes,
)
from gestor_tareas.dominio.cpo.errores import (
    consumo_pendiente_duplicado,
    consumo_pendiente_no_encontrado,
    cpo_no_encontrada,
    persona_no_asociada_al_servicio,
)
from gestor_tareas.dominio.servicio.errores import servicio_no_encontrado
from gestor_tareas.infraestructura.persistencia.modelos import (
    ConsumoPendienteModelo,
    CpoModelo,
    ServicioModelo,
    servicio_personas,
)
from gestor_tareas.infraestructura.persistencia.repositorios.conflictos import traducir_conflictos
from gestor_tareas.infraestructura.persistencia.repositorios.nombres_unicos import nombre_unico
from gestor_tareas.infraestructura.persistencia.repositorios.repositorio_cpos_sqlalchemy import (
    RepositorioCposSqlAlchemy,
    a_persona,
    a_servicio,
    registrar_consumo,
)


def _a_entidad(fila: ConsumoPendienteModelo) -> ConsumoPendiente:
    return ConsumoPendiente(
        id=fila.id,
        persona=a_persona(fila.persona),
        servicio=a_servicio(fila.servicio),
        mes=fila.mes,
        horas=fila.horas,
    )


class RepositorioConsumosPendientesSqlAlchemy:
    """Horas pendientes de CPO de cada servicio en MySQL; hay como mucho una por
    servicio, persona y mes (índice único).

    Bloqueos: el alta bloquea el servicio, igual que el cambio de sus personas, para que
    nadie quite del servicio a una persona a la que se le están apuntando horas. La
    asignación a una CPO bloquea el servicio y después la CPO, el mismo orden que el
    resto de operaciones de las CPOs.

    Cada operación de escritura confirma su transacción."""

    def __init__(self, sesion: Session) -> None:
        self._sesion = sesion

    def _confirmar[T](self, operacion: Callable[[], T]) -> T:
        with traducir_conflictos(self._sesion):
            try:
                resultado = operacion()
            except BaseException:
                self._sesion.rollback()
                raise
            self._sesion.commit()
        return resultado

    def listar(self, id_servicio: int) -> list[ConsumoPendiente]:
        if self._sesion.get(ServicioModelo, id_servicio) is None:
            raise servicio_no_encontrado(id_servicio)
        filas = self._sesion.scalars(
            select(ConsumoPendienteModelo).where(ConsumoPendienteModelo.servicio_id == id_servicio)
        ).all()
        return ordenar_consumos_pendientes(_a_entidad(f) for f in filas)

    def _obtener(self, id_pendiente: int) -> ConsumoPendiente:
        fila = self._sesion.get(ConsumoPendienteModelo, id_pendiente, populate_existing=True)
        if fila is None:
            raise consumo_pendiente_no_encontrado(id_pendiente)
        return _a_entidad(fila)

    def _bloquear_pendiente(self, id_servicio: int, id_pendiente: int) -> ConsumoPendienteModelo:
        fila = self._sesion.scalar(
            select(ConsumoPendienteModelo)
            .where(
                ConsumoPendienteModelo.id == id_pendiente,
                ConsumoPendienteModelo.servicio_id == id_servicio,
            )
            .with_for_update()
        )
        if fila is None:
            raise consumo_pendiente_no_encontrado(id_pendiente)
        return fila

    def crear(
        self, id_servicio: int, id_persona: int, mes: date, horas: Decimal
    ) -> ConsumoPendiente:
        def crear() -> int:
            if self._sesion.get(ServicioModelo, id_servicio, with_for_update=True) is None:
                raise servicio_no_encontrado(id_servicio)
            # Con bloqueo: una lectura normal podría ver una instantánea anterior al
            # bloqueo del servicio.
            asociada = self._sesion.scalar(
                select(servicio_personas.c.persona_id)
                .where(
                    servicio_personas.c.servicio_id == id_servicio,
                    servicio_personas.c.persona_id == id_persona,
                )
                .with_for_update(read=True)
            )
            if asociada is None:
                raise persona_no_asociada_al_servicio()
            with nombre_unico(consumo_pendiente_duplicado):
                fila = ConsumoPendienteModelo(
                    servicio_id=id_servicio, persona_id=id_persona, mes=mes, horas=horas
                )
                self._sesion.add(fila)
                self._sesion.flush()
            return fila.id

        return self._obtener(self._confirmar(crear))

    def cambiar(self, id_servicio: int, id_pendiente: int, horas: Decimal) -> ConsumoPendiente:
        def cambiar() -> None:
            self._bloquear_pendiente(id_servicio, id_pendiente).horas = horas
            self._sesion.flush()

        self._confirmar(cambiar)
        return self._obtener(id_pendiente)

    def eliminar(self, id_servicio: int, id_pendiente: int) -> None:
        def eliminar() -> None:
            resultado = self._sesion.execute(
                delete(ConsumoPendienteModelo).where(
                    ConsumoPendienteModelo.id == id_pendiente,
                    ConsumoPendienteModelo.servicio_id == id_servicio,
                )
            )
            if resultado.rowcount == 0:
                raise consumo_pendiente_no_encontrado(id_pendiente)

        self._confirmar(eliminar)

    def asignar(self, id_servicio: int, id_pendiente: int, id_cpo: int) -> Cpo:
        def asignar() -> None:
            # Sin servicio no hay pendiente: la respuesta es la del pendiente.
            if self._sesion.get(ServicioModelo, id_servicio, with_for_update=True) is None:
                raise consumo_pendiente_no_encontrado(id_pendiente)
            pendiente = self._bloquear_pendiente(id_servicio, id_pendiente)
            # El servicio de una CPO no cambia: se puede leer sin bloqueo.
            servicio_de_la_cpo = self._sesion.scalar(
                select(CpoModelo.servicio_id).where(CpoModelo.id == id_cpo)
            )
            if servicio_de_la_cpo != id_servicio:
                raise cpo_no_encontrada(id_cpo)
            registrar_consumo(
                self._sesion, id_cpo, pendiente.persona_id, pendiente.mes, pendiente.horas
            )
            self._sesion.execute(
                delete(ConsumoPendienteModelo).where(ConsumoPendienteModelo.id == id_pendiente)
            )

        self._confirmar(asignar)
        return RepositorioCposSqlAlchemy(self._sesion).obtener(id_cpo)
