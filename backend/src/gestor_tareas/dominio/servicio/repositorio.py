from typing import Protocol

from gestor_tareas.dominio.servicio.entidades import Servicio


class RepositorioServicios(Protocol):
    """Puerto de persistencia de los servicios."""

    def listar(self) -> list[Servicio]:
        """Devuelve todos los servicios en el orden de ``ordenar_servicios``."""
        ...

    def obtener(self, id_servicio: int) -> Servicio:
        """Devuelve el servicio. ``EntidadNoEncontradaError`` si no existe."""
        ...

    def crear(self, cliente: str, nombre: str) -> Servicio:
        """Da de alta un servicio y confirma. ``NombreDuplicadoError`` si ya existe otro
        con ese cliente y nombre sin distinguir mayúsculas."""
        ...

    def actualizar(self, id_servicio: int, cliente: str, nombre: str) -> Servicio:
        """Cambia el cliente y el nombre y confirma. ``EntidadNoEncontradaError`` si no
        existe y ``NombreDuplicadoError`` si otro servicio ya tiene ese cliente y
        nombre."""
        ...

    def eliminar(self, id_servicio: int) -> None:
        """Borra el servicio y confirma. ``EntidadNoEncontradaError`` si no existe."""
        ...
