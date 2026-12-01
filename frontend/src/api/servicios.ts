import { clienteApi } from '@/api/cliente'
import type { DatosServicio, Servicio } from '@/api/tipos'

const RUTA = '/servicios'

/** Servicios ordenados por cliente y después por nombre. */
export function listarServicios(): Promise<Servicio[]> {
  return clienteApi.obtener<Servicio[]>(RUTA)
}

export function obtenerServicio(id: number): Promise<Servicio> {
  return clienteApi.obtener<Servicio>(`${RUTA}/${id}`)
}

export function crearServicio(datos: DatosServicio): Promise<Servicio> {
  return clienteApi.crear<Servicio>(RUTA, datos)
}

export function actualizarServicio(id: number, datos: DatosServicio): Promise<Servicio> {
  return clienteApi.actualizar<Servicio>(`${RUTA}/${id}`, datos)
}

export function eliminarServicio(id: number): Promise<void> {
  return clienteApi.eliminar<void>(`${RUTA}/${id}`)
}
