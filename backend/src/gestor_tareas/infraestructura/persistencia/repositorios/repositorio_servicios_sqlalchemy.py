from collections.abc import Callable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from gestor_tareas.dominio.servicio.entidades import Servicio, ordenar_servicios
from gestor_tareas.dominio.servicio.errores import servicio_duplicado, servicio_no_encontrado
from gestor_tareas.infraestructura.persistencia.modelos import ServicioModelo
from gestor_tareas.infraestructura.persistencia.repositorios.conflictos import traducir_conflictos
from gestor_tareas.infraestructura.persistencia.repositorios.nombres_unicos import nombre_unico


def _a_entidad(fila: ServicioModelo) -> Servicio:
    return Servicio(id=fila.id, cliente=fila.cliente, nombre=fila.nombre)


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
            resultado = self._sesion.execute(
                delete(ServicioModelo).where(ServicioModelo.id == id_servicio)
            )
            if resultado.rowcount == 0:
                raise servicio_no_encontrado(id_servicio)

        self._confirmar(eliminar)
