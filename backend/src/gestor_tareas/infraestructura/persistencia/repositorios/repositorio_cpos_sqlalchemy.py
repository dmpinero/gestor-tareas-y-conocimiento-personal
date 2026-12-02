from collections.abc import Callable
from datetime import date
from decimal import Decimal

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from gestor_tareas.dominio.cpo.entidades import (
    ConsumoCpo,
    ConsumoDePersona,
    Cpo,
    CpoDeConsumo,
    DatosEconomicosCpo,
    ordenar_consumos,
    ordenar_consumos_de_persona,
    ordenar_cpos,
)
from gestor_tareas.dominio.cpo.errores import (
    consumo_duplicado,
    consumo_no_encontrado,
    cpo_duplicada,
    cpo_no_encontrada,
    persona_con_consumos_en_la_cpo,
    persona_no_asociada_a_la_cpo,
    personas_no_asociadas_al_servicio,
)
from gestor_tareas.dominio.persona.entidades import Persona, ordenar_personas
from gestor_tareas.dominio.persona.errores import persona_no_encontrada
from gestor_tareas.dominio.servicio.entidades import Servicio
from gestor_tareas.dominio.servicio.errores import servicio_no_encontrado
from gestor_tareas.infraestructura.persistencia.modelos import (
    ConsumoCpoModelo,
    ConsumoPendienteModelo,
    CpoModelo,
    PersonaModelo,
    ServicioModelo,
    cpo_personas,
    servicio_personas,
)
from gestor_tareas.infraestructura.persistencia.repositorios.conflictos import traducir_conflictos
from gestor_tareas.infraestructura.persistencia.repositorios.nombres_unicos import nombre_unico
from gestor_tareas.infraestructura.persistencia.repositorios.repositorios_catalogos_sqlalchemy import (  # noqa: E501
    personas_por_id,
)


def a_servicio(fila: ServicioModelo) -> Servicio:
    return Servicio(id=fila.id, cliente=fila.cliente, nombre=fila.nombre)


def a_persona(fila: PersonaModelo) -> Persona:
    return Persona(id=fila.id, nombre=fila.nombre)


def _a_entidad(fila: CpoModelo) -> Cpo:
    consumos = (
        ConsumoCpo(id=c.id, persona=a_persona(c.persona), mes=c.mes, horas=c.horas)
        for c in fila.consumos
    )
    return Cpo(
        id=fila.id,
        codigo=fila.codigo,
        horas=fila.horas,
        servicio=a_servicio(fila.servicio),
        personas=tuple(ordenar_personas(a_persona(p) for p in fila.personas)),
        consumos=tuple(ordenar_consumos(consumos)),
        descripcion=fila.descripcion,
        tarifa=fila.tarifa,
        facturado=fila.facturado,
        observaciones=fila.observaciones,
    )


def _guardar_economicos(fila: CpoModelo, economicos: DatosEconomicosCpo) -> None:
    fila.descripcion = economicos.descripcion
    fila.tarifa = economicos.tarifa
    fila.facturado = economicos.facturado
    fila.observaciones = economicos.observaciones


def bloquear_cpo(sesion: Session, id_cpo: int) -> CpoModelo:
    fila = sesion.get(CpoModelo, id_cpo, with_for_update=True, populate_existing=True)
    if fila is None:
        raise cpo_no_encontrada(id_cpo)
    return fila


def registrar_consumo(
    sesion: Session, id_cpo: int, id_persona: int, mes: date, horas: Decimal
) -> None:
    """Añade el consumo a la CPO sin confirmar: bloquea la CPO, exige que la persona sea
    de la CPO (``AsociacionInvalidaError``) y que no tenga ya un consumo en ese mes
    (``NombreDuplicadoError``). Lo usan el alta de consumos y la asignación de las horas
    pendientes de CPO."""
    bloquear_cpo(sesion, id_cpo)
    de_la_cpo = sesion.scalar(
        select(cpo_personas.c.persona_id).where(
            cpo_personas.c.cpo_id == id_cpo, cpo_personas.c.persona_id == id_persona
        )
    )
    if de_la_cpo is None:
        raise persona_no_asociada_a_la_cpo()
    with nombre_unico(consumo_duplicado):
        sesion.add(ConsumoCpoModelo(cpo_id=id_cpo, persona_id=id_persona, mes=mes, horas=horas))
        sesion.flush()


class RepositorioCposSqlAlchemy:
    """CPOs y sus consumos en MySQL. El código es único sin distinguir mayúsculas (lo
    compara MySQL con la intercalación de la columna, que respalda el índice único) y
    hay como mucho un consumo por CPO, persona y mes (índice único).

    Bloqueos: el alta y la edición de una CPO bloquean su servicio, igual que el cambio
    de las personas del servicio, para que nadie quite del servicio a una persona que
    se está metiendo en una CPO. La edición de una CPO y los cambios de sus consumos
    bloquean la CPO, para que nadie quite de la CPO a una persona que está
    consumiendo. Siempre en el orden servicio y después CPO.

    Cada operación de escritura confirma su transacción y devuelve la CPO releída tras
    confirmar."""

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

    def listar(self) -> list[Cpo]:
        filas = self._sesion.scalars(select(CpoModelo)).all()
        return ordenar_cpos(_a_entidad(f) for f in filas)

    def listar_de_servicio(self, id_servicio: int) -> list[Cpo]:
        if self._sesion.get(ServicioModelo, id_servicio) is None:
            raise servicio_no_encontrado(id_servicio)
        filas = self._sesion.scalars(
            select(CpoModelo).where(CpoModelo.servicio_id == id_servicio)
        ).all()
        return ordenar_cpos(_a_entidad(f) for f in filas)

    def obtener(self, id_cpo: int) -> Cpo:
        fila = self._sesion.get(CpoModelo, id_cpo)
        if fila is None:
            raise cpo_no_encontrada(id_cpo)
        return _a_entidad(fila)

    def _bloquear_servicio(self, id_servicio: int) -> None:
        if self._sesion.get(ServicioModelo, id_servicio, with_for_update=True) is None:
            raise servicio_no_encontrado(id_servicio)

    def _bloquear_cpo(self, id_cpo: int) -> CpoModelo:
        return bloquear_cpo(self._sesion, id_cpo)

    def _personas_del_servicio(self, id_servicio: int, ids_personas: list[int]) -> list[int]:
        """Los ids sin repetir. ``EntidadNoEncontradaError`` si alguna persona no existe
        y ``AsociacionInvalidaError`` si alguna no es del servicio. Lee con bloqueo:
        las lecturas normales podrían ver una instantánea anterior al bloqueo del
        servicio."""
        ids = [p.id for p in personas_por_id(self._sesion, ids_personas)]
        asociadas = set(
            self._sesion.scalars(
                select(servicio_personas.c.persona_id)
                .where(
                    servicio_personas.c.servicio_id == id_servicio,
                    servicio_personas.c.persona_id.in_(ids),
                )
                .with_for_update(read=True)
            ).all()
        )
        if asociadas != set(ids):
            raise personas_no_asociadas_al_servicio()
        return ids

    def crear(
        self,
        codigo: str,
        horas: Decimal,
        id_servicio: int,
        ids_personas: list[int],
        economicos: DatosEconomicosCpo,
    ) -> Cpo:
        def crear() -> int:
            self._bloquear_servicio(id_servicio)
            ids = self._personas_del_servicio(id_servicio, ids_personas)
            with nombre_unico(cpo_duplicada):
                fila = CpoModelo(codigo=codigo, horas=horas, servicio_id=id_servicio)
                _guardar_economicos(fila, economicos)
                self._sesion.add(fila)
                self._sesion.flush()
            if ids:
                self._sesion.execute(
                    insert(cpo_personas), [{"cpo_id": fila.id, "persona_id": i} for i in ids]
                )
            return fila.id

        return self.obtener(self._confirmar(crear))

    def actualizar(
        self,
        id_cpo: int,
        codigo: str,
        horas: Decimal,
        ids_personas: list[int],
        economicos: DatosEconomicosCpo,
    ) -> Cpo:
        def actualizar() -> int:
            # El servicio de una CPO no cambia: se puede leer sin bloqueo para bloquear
            # primero el servicio y después la CPO (el mismo orden que el resto).
            id_servicio = self._sesion.scalar(
                select(CpoModelo.servicio_id).where(CpoModelo.id == id_cpo)
            )
            if id_servicio is None:
                raise cpo_no_encontrada(id_cpo)
            self._bloquear_servicio(id_servicio)
            fila = self._bloquear_cpo(id_cpo)
            ids = self._personas_del_servicio(id_servicio, ids_personas)
            actuales = set(
                self._sesion.scalars(
                    select(cpo_personas.c.persona_id)
                    .where(cpo_personas.c.cpo_id == id_cpo)
                    .with_for_update()
                ).all()
            )
            quitadas = actuales - set(ids)
            if quitadas:
                con_consumos = self._sesion.scalar(
                    select(ConsumoCpoModelo.id)
                    .where(
                        ConsumoCpoModelo.cpo_id == id_cpo,
                        ConsumoCpoModelo.persona_id.in_(quitadas),
                    )
                    .limit(1)
                    .with_for_update(read=True)
                )
                if con_consumos is not None:
                    raise persona_con_consumos_en_la_cpo()
                self._sesion.execute(
                    delete(cpo_personas).where(
                        cpo_personas.c.cpo_id == id_cpo,
                        cpo_personas.c.persona_id.in_(quitadas),
                    )
                )
            anadidas = [i for i in ids if i not in actuales]
            if anadidas:
                self._sesion.execute(
                    insert(cpo_personas), [{"cpo_id": id_cpo, "persona_id": i} for i in anadidas]
                )
            with nombre_unico(cpo_duplicada):
                fila.codigo = codigo
                fila.horas = horas
                _guardar_economicos(fila, economicos)
                self._sesion.flush()
            return id_cpo

        return self.obtener(self._confirmar(actualizar))

    def eliminar(self, id_cpo: int) -> None:
        def eliminar() -> None:
            # Sus personas y consumos los borra el ON DELETE CASCADE.
            resultado = self._sesion.execute(delete(CpoModelo).where(CpoModelo.id == id_cpo))
            if resultado.rowcount == 0:
                raise cpo_no_encontrada(id_cpo)

        self._confirmar(eliminar)

    def anadir_consumo(self, id_cpo: int, id_persona: int, mes: date, horas: Decimal) -> Cpo:
        def anadir() -> int:
            registrar_consumo(self._sesion, id_cpo, id_persona, mes, horas)
            return id_cpo

        return self.obtener(self._confirmar(anadir))

    def _consumo_de_la_cpo(self, id_cpo: int, id_consumo: int) -> ConsumoCpoModelo:
        consumo = self._sesion.scalar(
            select(ConsumoCpoModelo)
            .where(ConsumoCpoModelo.id == id_consumo, ConsumoCpoModelo.cpo_id == id_cpo)
            .with_for_update()
        )
        if consumo is None:
            raise consumo_no_encontrado(id_consumo)
        return consumo

    def cambiar_consumo(self, id_cpo: int, id_consumo: int, horas: Decimal) -> Cpo:
        def cambiar() -> int:
            self._bloquear_cpo(id_cpo)
            self._consumo_de_la_cpo(id_cpo, id_consumo).horas = horas
            self._sesion.flush()
            return id_cpo

        return self.obtener(self._confirmar(cambiar))

    def eliminar_consumo(self, id_cpo: int, id_consumo: int) -> Cpo:
        def eliminar() -> int:
            self._bloquear_cpo(id_cpo)
            self._consumo_de_la_cpo(id_cpo, id_consumo)
            self._sesion.execute(delete(ConsumoCpoModelo).where(ConsumoCpoModelo.id == id_consumo))
            return id_cpo

        return self.obtener(self._confirmar(eliminar))

    def _comprobar_persona(self, id_persona: int) -> None:
        if self._sesion.get(PersonaModelo, id_persona) is None:
            raise persona_no_encontrada(id_persona)

    def consumos_de_persona(self, id_persona: int) -> list[ConsumoDePersona]:
        self._comprobar_persona(id_persona)
        # Las CPOs enteras (con los consumos de todas sus personas) para saber lo que
        # les queda al final de cada mes.
        ids_cpos = select(ConsumoCpoModelo.cpo_id).where(ConsumoCpoModelo.persona_id == id_persona)
        cpos = [
            _a_entidad(f)
            for f in self._sesion.scalars(select(CpoModelo).where(CpoModelo.id.in_(ids_cpos)))
        ]
        consumos = [
            ConsumoDePersona(
                id=c.id,
                mes=c.mes,
                horas=c.horas,
                servicio=cpo.servicio,
                cpo=CpoDeConsumo(
                    id=cpo.id,
                    codigo=cpo.codigo,
                    horas=cpo.horas,
                    tarifa=cpo.tarifa,
                    horas_restantes_fin_mes=cpo.horas_restantes_al_final_de(c.mes),
                    servicio=cpo.servicio,
                ),
            )
            for cpo in cpos
            for c in cpo.consumos
            if c.persona.id == id_persona
        ]
        pendientes = self._sesion.scalars(
            select(ConsumoPendienteModelo).where(ConsumoPendienteModelo.persona_id == id_persona)
        ).all()
        consumos.extend(
            ConsumoDePersona(
                id=p.id, mes=p.mes, horas=p.horas, servicio=a_servicio(p.servicio), cpo=None
            )
            for p in pendientes
        )
        return ordenar_consumos_de_persona(consumos)

    def cpos_de_persona(self, id_persona: int) -> list[Cpo]:
        self._comprobar_persona(id_persona)
        ids_cpos = select(cpo_personas.c.cpo_id).where(cpo_personas.c.persona_id == id_persona)
        filas = self._sesion.scalars(select(CpoModelo).where(CpoModelo.id.in_(ids_cpos))).all()
        return ordenar_cpos(_a_entidad(f) for f in filas)
