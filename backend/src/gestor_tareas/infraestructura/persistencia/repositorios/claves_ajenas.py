"""Traducción de los borrados que impide una clave ajena (RESTRICT) de MySQL."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from sqlalchemy.exc import IntegrityError

from gestor_tareas.dominio.excepciones import EntidadConDependenciasError

# Error de MySQL al borrar una fila que otra tabla referencia ("Cannot delete or update
# a parent row: a foreign key constraint fails").
_FILA_REFERENCIADA = 1451


def _es_fila_referenciada(error: IntegrityError) -> bool:
    argumentos = getattr(error.orig, "args", ())
    return bool(argumentos) and argumentos[0] == _FILA_REFERENCIADA


@contextmanager
def sin_dependencias(
    error_si_referenciada: Callable[[], EntidadConDependenciasError],
) -> Iterator[None]:
    """Traduce el borrado de una fila que otra tabla referencia en
    ``EntidadConDependenciasError``. La comprobación la hace la propia base de datos al
    borrar, así que no hay carrera con quien añade una referencia a la vez."""
    try:
        yield
    except IntegrityError as error:
        if not _es_fila_referenciada(error):
            raise
        raise error_si_referenciada() from error
