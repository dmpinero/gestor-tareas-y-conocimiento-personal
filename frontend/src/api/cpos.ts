import { clienteApi } from '@/api/cliente'
import type {
  ConsumoPendiente,
  CpoDetalle,
  CpoResumen,
  DatosConsumo,
  DatosConsumoPendiente,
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

// Horas «Pdte CPO» de un servicio: consumos sin CPO que se asignan después.

/** Pendientes del servicio, por mes descendente y nombre de persona. */
export function listarConsumosPendientes(idServicio: number): Promise<ConsumoPendiente[]> {
  return clienteApi.obtener<ConsumoPendiente[]>(`/servicios/${idServicio}/consumos-pendientes`)
}

export function crearConsumoPendiente(
  idServicio: number,
  datos: DatosConsumoPendiente,
): Promise<ConsumoPendiente> {
  return clienteApi.crear<ConsumoPendiente>(`/servicios/${idServicio}/consumos-pendientes`, datos)
}

export function actualizarConsumoPendiente(
  idServicio: number,
  idPendiente: number,
  horas: number,
): Promise<ConsumoPendiente> {
  return clienteApi.actualizar<ConsumoPendiente>(
    `/servicios/${idServicio}/consumos-pendientes/${idPendiente}`,
    { horas },
  )
}

export function eliminarConsumoPendiente(idServicio: number, idPendiente: number): Promise<void> {
  return clienteApi.eliminar<void>(`/servicios/${idServicio}/consumos-pendientes/${idPendiente}`)
}

/** Pasa el pendiente a un consumo de la CPO y devuelve la CPO recalculada. */
export function asignarConsumoPendiente(
  idServicio: number,
  idPendiente: number,
  idCpo: number,
): Promise<CpoDetalle> {
  return clienteApi.crear<CpoDetalle>(
    `/servicios/${idServicio}/consumos-pendientes/${idPendiente}/asignar`,
    { cpo_id: idCpo },
  )
}
