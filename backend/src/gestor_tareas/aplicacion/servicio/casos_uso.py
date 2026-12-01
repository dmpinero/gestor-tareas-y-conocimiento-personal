from gestor_tareas.aplicacion.reintentos import reintentar_si_hay_conflicto
from gestor_tareas.dominio.persona.entidades import Persona
from gestor_tareas.dominio.servicio.entidades import Servicio
from gestor_tareas.dominio.servicio.repositorio import RepositorioServicios


class _CasoDeUsoServicios:
    def __init__(self, repositorio: RepositorioServicios) -> None:
        self._repositorio = repositorio


class ListarServicios(_CasoDeUsoServicios):
    def ejecutar(self) -> list[Servicio]:
        return self._repositorio.listar()


class ObtenerServicio(_CasoDeUsoServicios):
    def ejecutar(self, id_servicio: int) -> Servicio:
        return self._repositorio.obtener(id_servicio)


class CrearServicio(_CasoDeUsoServicios):
    """Da de alta un servicio; no puede repetirse el par cliente y nombre (sin
    mayúsculas)."""

    def ejecutar(self, cliente: str, nombre: str) -> Servicio:
        return reintentar_si_hay_conflicto(lambda: self._repositorio.crear(cliente, nombre))


class ActualizarServicio(_CasoDeUsoServicios):
    """Cambia el cliente y el nombre del servicio."""

    def ejecutar(self, id_servicio: int, cliente: str, nombre: str) -> Servicio:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.actualizar(id_servicio, cliente, nombre)
        )


class EliminarServicio(_CasoDeUsoServicios):
    """Elimina el servicio."""

    def ejecutar(self, id_servicio: int) -> None:
        reintentar_si_hay_conflicto(lambda: self._repositorio.eliminar(id_servicio))


class ListarPersonasDeServicio(_CasoDeUsoServicios):
    def ejecutar(self, id_servicio: int) -> list[Persona]:
        return self._repositorio.personas(id_servicio)


class AsignarPersonasAServicio(_CasoDeUsoServicios):
    """Reemplaza las personas asociadas al servicio."""

    def ejecutar(self, id_servicio: int, ids_personas: list[int]) -> list[Persona]:
        return reintentar_si_hay_conflicto(
            lambda: self._repositorio.asignar_personas(id_servicio, ids_personas)
        )
