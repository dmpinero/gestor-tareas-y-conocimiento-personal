import { clienteApi } from '@/api/cliente'
import type {
  CpoDetalle,
  CpoResumen,
  DatosConsumo,
  DatosCrearCpo,
  DatosEditarCpo,
} from '@/api/tipos'

const RUTA = '/cpos'

/** Todas las CPOs, por servicio (cliente, nombre) y código. */
export function listarCpos(): Promise<CpoResumen[]> {
  return clienteApi.obtener<CpoResumen[]>(RUTA)
}

/** CPOs de un servicio, por código. */
export function listarCposServicio(idServicio: number): Promise<CpoResumen[]> {
  return clienteApi.obtener<CpoResumen[]>(`/servicios/${idServicio}/cpos`)
}

export function obtenerCpo(id: number): Promise<CpoDetalle> {
  return clienteApi.obtener<CpoDetalle>(`${RUTA}/${id}`)
}

export function crearCpo(datos: DatosCrearCpo): Promise<CpoDetalle> {
  return clienteApi.crear<CpoDetalle>(RUTA, datos)
}

export function actualizarCpo(id: number, datos: DatosEditarCpo): Promise<CpoDetalle> {
  return clienteApi.actualizar<CpoDetalle>(`${RUTA}/${id}`, datos)
}

/** Borra la CPO con sus consumos. */
export function eliminarCpo(id: number): Promise<void> {
  return clienteApi.eliminar<void>(`${RUTA}/${id}`)
}

// Las operaciones sobre consumos devuelven la CPO completa ya recalculada.

export function crearConsumo(idCpo: number, datos: DatosConsumo): Promise<CpoDetalle> {
  return clienteApi.crear<CpoDetalle>(`${RUTA}/${idCpo}/consumos`, datos)
}

export function actualizarConsumo(
  idCpo: number,
  idConsumo: number,
  horas: number,
): Promise<CpoDetalle> {
  return clienteApi.actualizar<CpoDetalle>(`${RUTA}/${idCpo}/consumos/${idConsumo}`, { horas })
}

export function eliminarConsumo(idCpo: number, idConsumo: number): Promise<CpoDetalle> {
  return clienteApi.eliminar<CpoDetalle>(`${RUTA}/${idCpo}/consumos/${idConsumo}`)
}
