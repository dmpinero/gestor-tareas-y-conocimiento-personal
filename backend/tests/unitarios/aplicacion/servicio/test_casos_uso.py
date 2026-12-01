"""Casos de uso de los servicios: delegan en el repositorio y repiten la operación
entera si choca con otra simultánea."""

import pytest

from gestor_tareas.aplicacion.servicio.casos_uso import (
    ActualizarServicio,
    CrearServicio,
    EliminarServicio,
    ListarServicios,
    ObtenerServicio,
)
from gestor_tareas.dominio.excepciones import (
    ConflictoDeConcurrenciaError,
    EntidadNoEncontradaError,
)
from gestor_tareas.dominio.servicio.entidades import Servicio, ordenar_servicios
from gestor_tareas.dominio.servicio.errores import servicio_no_encontrado


class _RepositorioEnMemoria:
    def __init__(self, conflictos: int = 0) -> None:
        self.servicios: dict[int, Servicio] = {}
        self.llamadas: list[str] = []
        self._conflictos = conflictos
        self._siguiente = 1

    def _quizas_conflicto(self, operacion: str) -> None:
        self.llamadas.append(operacion)
        if self._conflictos:
            self._conflictos -= 1
            raise ConflictoDeConcurrenciaError()

    def listar(self) -> list[Servicio]:
        return ordenar_servicios(self.servicios.values())

    def obtener(self, id_servicio: int) -> Servicio:
        if id_servicio not in self.servicios:
            raise servicio_no_encontrado(id_servicio)
        return self.servicios[id_servicio]

    def crear(self, cliente: str, nombre: str) -> Servicio:
        self._quizas_conflicto("crear")
        servicio = Servicio(id=self._siguiente, cliente=cliente, nombre=nombre)
        self._siguiente += 1
        self.servicios[servicio.id] = servicio
        return servicio

    def actualizar(self, id_servicio: int, cliente: str, nombre: str) -> Servicio:
        self._quizas_conflicto("actualizar")
        self.servicios[id_servicio] = Servicio(id=id_servicio, cliente=cliente, nombre=nombre)
        return self.servicios[id_servicio]

    def eliminar(self, id_servicio: int) -> None:
        self._quizas_conflicto("eliminar")
        del self.servicios[id_servicio]


def test_crear_listar_obtener_actualizar_y_eliminar() -> None:
    repositorio = _RepositorioEnMemoria()

    creado = CrearServicio(repositorio).ejecutar("Zeta", "Soporte")
    CrearServicio(repositorio).ejecutar("acme", "Web")
    assert creado == Servicio(id=1, cliente="Zeta", nombre="Soporte")
    assert [s.id for s in ListarServicios(repositorio).ejecutar()] == [2, 1]
    assert ObtenerServicio(repositorio).ejecutar(1) == creado

    actualizado = ActualizarServicio(repositorio).ejecutar(1, "Beta", "Auditoría")
    assert actualizado == Servicio(id=1, cliente="Beta", nombre="Auditoría")

    EliminarServicio(repositorio).ejecutar(2)
    assert ListarServicios(repositorio).ejecutar() == [actualizado]


def test_obtener_un_servicio_que_no_existe_lanza_no_encontrado() -> None:
    with pytest.raises(EntidadNoEncontradaError, match="^Servicio no encontrado$"):
        ObtenerServicio(_RepositorioEnMemoria()).ejecutar(99)


def test_las_operaciones_de_gestion_se_reintentan_si_hay_conflicto() -> None:
    repositorio = _RepositorioEnMemoria(conflictos=1)
    assert CrearServicio(repositorio).ejecutar("Acme", "Web").nombre == "Web"

    repositorio._conflictos = 1
    ActualizarServicio(repositorio).ejecutar(1, "Acme", "Soporte")
    repositorio._conflictos = 1
    EliminarServicio(repositorio).ejecutar(1)

    assert repositorio.llamadas == ["crear"] * 2 + ["actualizar"] * 2 + ["eliminar"] * 2
    assert repositorio.servicios == {}
