import { clienteApi } from '@/api/cliente'
import type { ConsumoPersona, Persona } from '@/api/tipos'

const RUTA = '/personas'

/** Catálogo de personas, ordenado por nombre. */
export function listarPersonas(): Promise<Persona[]> {
  return clienteApi.obtener<Persona[]>(RUTA)
}

export function crearPersona(nombre: string): Promise<Persona> {
  return clienteApi.crear<Persona>(RUTA, { nombre })
}

export function renombrarPersona(id: number, nombre: string): Promise<Persona> {
  return clienteApi.actualizar<Persona>(`${RUTA}/${id}`, { nombre })
}

/** 409 si la persona tiene tareas, servicios, CPOs o consumos. */
export function eliminarPersona(id: number): Promise<void> {
  return clienteApi.eliminar<void>(`${RUTA}/${id}`)
}

/** Histórico de consumos de la persona, por mes descendente y código de CPO. */
export function listarConsumosPersona(id: number): Promise<ConsumoPersona[]> {
  return clienteApi.obtener<ConsumoPersona[]>(`${RUTA}/${id}/consumos`)
}

/** Personas asociadas a un servicio, ordenadas por nombre. */
export function listarPersonasServicio(idServicio: number): Promise<Persona[]> {
  return clienteApi.obtener<Persona[]>(`/servicios/${idServicio}/personas`)
}

/** Reemplaza las personas del servicio y devuelve la lista resultante. */
export function asignarPersonasServicio(idServicio: number, ids: number[]): Promise<Persona[]> {
  return clienteApi.actualizar<Persona[]>(`/servicios/${idServicio}/personas`, { personas: ids })
}
