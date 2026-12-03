from collections.abc import Callable

from sqlalchemy import ColumnElement, delete, insert, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from gestor_tareas.dominio.persona.entidades import Persona, ordenar_personas
from gestor_tareas.dominio.servicio.entidades import Servicio, ordenar_servicios
from gestor_tareas.dominio.servicio.errores import (
    persona_con_consumos_pendientes_en_el_servicio,
    persona_con_cpos_del_servicio,
    servicio_con_consumos_pendientes,
    servicio_con_cpos,
    servicio_duplicado,
    servicio_no_encontrado,
)
from gestor_tareas.infraestructura.persistencia.modelos import (
    ConsumoPendienteModelo,
    CpoModelo,
    PersonaModelo,
    ServicioModelo,
    cpo_personas,
    servicio_personas,
)
from gestor_tareas.infraestructura.persistencia.repositorios.claves_ajenas import sin_dependencias
from gestor_tareas.infraestructura.persistencia.repositorios.conflictos import traducir_conflictos
from gestor_tareas.infraestructura.persistencia.repositorios.nombres_unicos import nombre_unico
from gestor_tareas.infraestructura.persistencia.repositorios.repositorios_catalogos_sqlalchemy import (  # noqa: E501
    personas_por_id,
)


def _a_entidad(fila: ServicioModelo) -> Servicio:
    return Servicio(id=fila.id, cliente=fila.cliente, nombre=fila.nombre)


def _a_persona(fila: PersonaModelo) -> Persona:
    return Persona(id=fila.id, nombre=fila.nombre)


class RepositorioServiciosSqlAlchemy:
    """Servicios en MySQL. El par (cliente, nombre) es único sin distinguir mayúsculas
    (lo compara MySQL con la intercalación de las columnas, que respalda el índice
    único). Cada operación de gestión confirma su transacción."""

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

    def listar(self) -> list[Servicio]:
        filas = self._sesion.scalars(select(ServicioModelo)).all()
        return ordenar_servicios(_a_entidad(f) for f in filas)

    def obtener(self, id_servicio: int) -> Servicio:
        fila = self._sesion.get(ServicioModelo, id_servicio)
        if fila is None:
            raise servicio_no_encontrado(id_servicio)
        return _a_entidad(fila)

    def crear(self, cliente: str, nombre: str) -> Servicio:
        def crear() -> Servicio:
            with nombre_unico(servicio_duplicado):
                fila = ServicioModelo(cliente=cliente, nombre=nombre)
                self._sesion.add(fila)
                self._sesion.flush()
            return _a_entidad(fila)

        return self._confirmar(crear)

    def actualizar(self, id_servicio: int, cliente: str, nombre: str) -> Servicio:
        def actualizar() -> Servicio:
            fila = self._sesion.get(ServicioModelo, id_servicio, with_for_update=True)
            if fila is None:
                raise servicio_no_encontrado(id_servicio)
            with nombre_unico(servicio_duplicado):
                fila.cliente = cliente
                fila.nombre = nombre
                self._sesion.flush()
            return _a_entidad(fila)

        return self._confirmar(actualizar)

    def eliminar(self, id_servicio: int) -> None:
        def eliminar() -> None:
            # Las asociaciones con personas las borra el ON DELETE CASCADE; las CPOs y
            # las horas pendientes de CPO (RESTRICT) impiden el borrado. Con el servicio
            # bloqueado (como al dar de alta CPOs y horas pendientes) se comprueba qué
            # lo impide para dar el mensaje que toca.
            if self._sesion.get(ServicioModelo, id_servicio, with_for_update=True) is None:
                raise servicio_no_encontrado(id_servicio)
            if self._tiene(CpoModelo.id, CpoModelo.servicio_id == id_servicio):
                raise servicio_con_cpos()
            if self._tiene(
                ConsumoPendienteModelo.id, ConsumoPendienteModelo.servicio_id == id_servicio
            ):
                raise servicio_con_consumos_pendientes()
            with sin_dependencias(servicio_con_cpos):
                resultado = self._sesion.execute(
                    delete(ServicioModelo).where(ServicioModelo.id == id_servicio)
                )
            if resultado.rowcount == 0:
                raise servicio_no_encontrado(id_servicio)

        self._confirmar(eliminar)

    def _tiene(
        self, columna: InstrumentedAttribute[int], *condiciones: ColumnElement[bool]
    ) -> bool:
        return self._sesion.scalar(select(columna).where(*condiciones).limit(1)) is not None

    def personas(self, id_servicio: int) -> list[Persona]:
        if self._sesion.get(ServicioModelo, id_servicio) is None:
            raise servicio_no_encontrado(id_servicio)
        filas = self._sesion.scalars(
            select(PersonaModelo)
            .join(servicio_personas, servicio_personas.c.persona_id == PersonaModelo.id)
            .where(servicio_personas.c.servicio_id == id_servicio)
        ).all()
        return ordenar_personas(_a_persona(f) for f in filas)

    def asignar_personas(self, id_servicio: int, ids_personas: list[int]) -> list[Persona]:
        def asignar() -> list[Persona]:
            # El bloqueo del servicio ordena esta operación con las altas y ediciones
            # de sus CPOs, que también lo bloquean: nadie mete en una CPO a una persona
            # que se está quitando del servicio. Es la primera lectura de la
            # transacción, así que las siguientes ven lo confirmado hasta tenerlo.
            if self._sesion.get(ServicioModelo, id_servicio, with_for_update=True) is None:
                raise servicio_no_encontrado(id_servicio)
            personas = personas_por_id(self._sesion, ids_personas)
            nuevas_ids = {p.id for p in personas}
            actuales = set(
                self._sesion.scalars(
                    select(servicio_personas.c.persona_id).where(
                        servicio_personas.c.servicio_id == id_servicio
                    )
                ).all()
            )
            quitadas = actuales - nuevas_ids
            if quitadas:
                en_alguna_cpo = self._sesion.scalar(
                    select(cpo_personas.c.persona_id)
                    .join(CpoModelo, CpoModelo.id == cpo_personas.c.cpo_id)
                    .where(
                        CpoModelo.servicio_id == id_servicio,
                        cpo_personas.c.persona_id.in_(quitadas),
                    )
                    .limit(1)
                )
                if en_alguna_cpo is not None:
                    raise persona_con_cpos_del_servicio()
                if self._tiene(
                    ConsumoPendienteModelo.id,
                    ConsumoPendienteModelo.servicio_id == id_servicio,
                    ConsumoPendienteModelo.persona_id.in_(quitadas),
                ):
                    raise persona_con_consumos_pendientes_en_el_servicio()
                self._sesion.execute(
                    delete(servicio_personas).where(
                        servicio_personas.c.servicio_id == id_servicio,
                        servicio_personas.c.persona_id.in_(quitadas),
                    )
                )
            anadidas = [p.id for p in personas if p.id not in actuales]
            if anadidas:
                self._sesion.execute(
                    insert(servicio_personas),
                    [{"servicio_id": id_servicio, "persona_id": i} for i in anadidas],
                )
            return ordenar_personas(_a_persona(p) for p in personas)

        return self._confirmar(asignar)
