from collections.abc import Callable
from datetime import datetime

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from gestor_tareas.dominio.gantt.entidades import (
    COLORES_POR_DEFECTO,
    ColoresGantt,
    ContenidoGantt,
    DiagramaGantt,
    EnlaceGantt,
    ResumenDiagramaGantt,
    TareaGantt,
    ordenar_diagramas,
)
from gestor_tareas.dominio.gantt.errores import diagrama_duplicado, diagrama_no_encontrado
from gestor_tareas.infraestructura.persistencia.modelos import (
    DiagramaGanttModelo,
    EnlaceGanttModelo,
    TareaGanttModelo,
)
from gestor_tareas.infraestructura.persistencia.repositorios.conflictos import traducir_conflictos
from gestor_tareas.infraestructura.persistencia.repositorios.nombres_unicos import nombre_unico


def _a_tarea(fila: TareaGanttModelo) -> TareaGantt:
    return TareaGantt(
        id=fila.id,
        texto=fila.texto,
        inicio=fila.inicio,
        fin=fila.fin,
        progreso=fila.progreso,
        tipo=fila.tipo,
        padre=fila.padre_id,
    )


def _a_colores(fila: DiagramaGanttModelo) -> ColoresGantt:
    return ColoresGantt(
        tarea=fila.color_tarea,
        subtarea=fila.color_subtarea,
        resumen=fila.color_resumen,
        hito=fila.color_hito,
    )


def _a_enlace(fila: EnlaceGanttModelo) -> EnlaceGantt:
    return EnlaceGantt(id=fila.id, origen=fila.origen_id, destino=fila.destino_id, tipo=fila.tipo)


class RepositorioDiagramasGanttSqlAlchemy:
    """Diagramas de Gantt en MySQL. El nombre es único sin distinguir mayúsculas (lo
    compara MySQL con la intercalación de la columna, que respalda el índice único).
    Cada operación de gestión confirma su transacción; las que cambian un diagrama lo
    bloquean antes (FOR UPDATE), así que dos cambios simultáneos del mismo diagrama se
    hacen uno detrás de otro."""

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

    def listar(self) -> list[ResumenDiagramaGantt]:
        totales = (
            select(
                TareaGanttModelo.diagrama_id,
                func.count(TareaGanttModelo.id).label("num_tareas"),
                func.min(TareaGanttModelo.inicio).label("inicio"),
                func.max(TareaGanttModelo.fin).label("fin"),
            )
            .group_by(TareaGanttModelo.diagrama_id)
            .subquery()
        )
        filas = self._sesion.execute(
            select(
                DiagramaGanttModelo, totales.c.num_tareas, totales.c.inicio, totales.c.fin
            ).outerjoin(totales, totales.c.diagrama_id == DiagramaGanttModelo.id)
        ).all()
        return ordenar_diagramas(
            ResumenDiagramaGantt(
                id=diagrama.id,
                nombre=diagrama.nombre,
                descripcion=diagrama.descripcion,
                num_tareas=num_tareas or 0,
                inicio=inicio,
                fin=fin,
                actualizado=diagrama.actualizado,
            )
            for diagrama, num_tareas, inicio, fin in filas
        )

    def obtener(self, id_diagrama: int) -> DiagramaGantt:
        fila = self._sesion.get(DiagramaGanttModelo, id_diagrama)
        if fila is None:
            raise diagrama_no_encontrado(id_diagrama)
        return self._detalle(fila)

    def _detalle(self, fila: DiagramaGanttModelo) -> DiagramaGantt:
        tareas = self._sesion.scalars(
            select(TareaGanttModelo)
            .where(TareaGanttModelo.diagrama_id == fila.id)
            .order_by(TareaGanttModelo.orden, TareaGanttModelo.id)
        ).all()
        enlaces = self._sesion.scalars(
            select(EnlaceGanttModelo)
            .where(EnlaceGanttModelo.diagrama_id == fila.id)
            .order_by(EnlaceGanttModelo.id)
        ).all()
        return DiagramaGantt(
            id=fila.id,
            nombre=fila.nombre,
            descripcion=fila.descripcion,
            actualizado=fila.actualizado,
            colores=_a_colores(fila),
            tareas=tuple(_a_tarea(t) for t in tareas),
            enlaces=tuple(_a_enlace(e) for e in enlaces),
        )

    def _bloquear(self, id_diagrama: int) -> DiagramaGanttModelo:
        fila = self._sesion.get(DiagramaGanttModelo, id_diagrama, with_for_update=True)
        if fila is None:
            raise diagrama_no_encontrado(id_diagrama)
        return fila

    def crear(self, nombre: str, descripcion: str | None, ahora: datetime) -> DiagramaGantt:
        def crear() -> DiagramaGantt:
            with nombre_unico(diagrama_duplicado):
                fila = DiagramaGanttModelo(
                    nombre=nombre,
                    descripcion=descripcion,
                    actualizado=ahora,
                    color_tarea=COLORES_POR_DEFECTO.tarea,
                    color_subtarea=COLORES_POR_DEFECTO.subtarea,
                    color_resumen=COLORES_POR_DEFECTO.resumen,
                    color_hito=COLORES_POR_DEFECTO.hito,
                )
                self._sesion.add(fila)
                self._sesion.flush()
            return DiagramaGantt(
                id=fila.id,
                nombre=fila.nombre,
                descripcion=fila.descripcion,
                actualizado=ahora,
                colores=_a_colores(fila),
            )

        return self._confirmar(crear)

    def actualizar(
        self, id_diagrama: int, nombre: str, descripcion: str | None, ahora: datetime
    ) -> DiagramaGantt:
        def actualizar() -> DiagramaGantt:
            fila = self._bloquear(id_diagrama)
            with nombre_unico(diagrama_duplicado):
                fila.nombre = nombre
                fila.descripcion = descripcion
                fila.actualizado = ahora
                self._sesion.flush()
            return self._detalle(fila)

        return self._confirmar(actualizar)

    def _soltar_padres(self, id_diagrama: int) -> None:
        """Deja sin padre las tareas del diagrama antes de borrarlas: así su borrado no
        encadena cascadas entre tareas (InnoDB solo admite 15 niveles)."""
        self._sesion.execute(
            update(TareaGanttModelo)
            .where(TareaGanttModelo.diagrama_id == id_diagrama)
            .values(padre_id=None)
        )

    def eliminar(self, id_diagrama: int) -> None:
        def eliminar() -> None:
            self._bloquear(id_diagrama)
            self._soltar_padres(id_diagrama)
            # Las tareas y los enlaces los borra el ON DELETE CASCADE.
            self._sesion.execute(
                delete(DiagramaGanttModelo).where(DiagramaGanttModelo.id == id_diagrama)
            )

        self._confirmar(eliminar)

    def reemplazar_contenido(
        self, id_diagrama: int, contenido: ContenidoGantt, ahora: datetime
    ) -> DiagramaGantt:
        def reemplazar() -> DiagramaGantt:
            fila = self._bloquear(id_diagrama)
            self._sesion.execute(
                delete(EnlaceGanttModelo).where(EnlaceGanttModelo.diagrama_id == id_diagrama)
            )
            self._soltar_padres(id_diagrama)
            self._sesion.execute(
                delete(TareaGanttModelo).where(TareaGanttModelo.diagrama_id == id_diagrama)
            )
            # Primero las tareas sin padre, para que todas tengan id; después se les pone
            # el padre (una clave de la petición) y por último los enlaces.
            nuevas = [
                TareaGanttModelo(
                    diagrama_id=id_diagrama,
                    padre_id=None,
                    orden=orden,
                    texto=tarea.texto,
                    inicio=tarea.inicio,
                    fin=tarea.fin,
                    progreso=tarea.progreso,
                    tipo=tarea.tipo,
                )
                for orden, tarea in enumerate(contenido.tareas)
            ]
            self._sesion.add_all(nuevas)
            self._sesion.flush()
            ids = {t.clave: f.id for t, f in zip(contenido.tareas, nuevas, strict=True)}
            for tarea, nueva in zip(contenido.tareas, nuevas, strict=True):
                if tarea.padre is not None:
                    nueva.padre_id = ids[tarea.padre]
            if contenido.enlaces:
                self._sesion.execute(
                    insert(EnlaceGanttModelo),
                    [
                        {
                            "diagrama_id": id_diagrama,
                            "origen_id": ids[e.origen],
                            "destino_id": ids[e.destino],
                            "tipo": e.tipo,
                        }
                        for e in contenido.enlaces
                    ],
                )
            if contenido.colores is not None:
                fila.color_tarea = contenido.colores.tarea
                fila.color_subtarea = contenido.colores.subtarea
                fila.color_resumen = contenido.colores.resumen
                fila.color_hito = contenido.colores.hito
            fila.actualizado = ahora
            self._sesion.flush()
            return self._detalle(fila)

        return self._confirmar(reemplazar)
