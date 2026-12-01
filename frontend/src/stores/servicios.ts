import { defineStore } from 'pinia'
import { ref } from 'vue'

import { ErrorApi } from '@/api/cliente'
import {
  actualizarServicio,
  crearServicio,
  eliminarServicio,
  listarServicios,
  obtenerServicio,
} from '@/api/servicios'
import type { DatosServicio, Servicio } from '@/api/tipos'

// Reglas de los campos de un servicio, las mismas que aplica la API: ambos
// obligatorios, sin los espacios de los extremos y de hasta 200 caracteres.
export const MAX_CAMPO_SERVICIO = 200
export const ERROR_CLIENTE_OBLIGATORIO = 'El cliente es obligatorio.'
export const ERROR_NOMBRE_OBLIGATORIO = 'El nombre del servicio es obligatorio.'
export const ERROR_CLIENTE_LARGO = `El cliente no puede superar los ${MAX_CAMPO_SERVICIO} caracteres.`
export const ERROR_NOMBRE_LARGO = `El nombre del servicio no puede superar los ${MAX_CAMPO_SERVICIO} caracteres.`

export interface ErroresServicio {
  cliente?: string
  nombre?: string
}

/** Datos recortados y válidos, o el error de cada campo que no lo es. */
export function validarServicio(
  datos: DatosServicio,
): { datos: DatosServicio } | { errores: ErroresServicio } {
  const cliente = datos.cliente.trim()
  const nombre = datos.nombre.trim()
  const errores: ErroresServicio = {}
  if (!cliente) errores.cliente = ERROR_CLIENTE_OBLIGATORIO
  else if (cliente.length > MAX_CAMPO_SERVICIO) errores.cliente = ERROR_CLIENTE_LARGO
  if (!nombre) errores.nombre = ERROR_NOMBRE_OBLIGATORIO
  else if (nombre.length > MAX_CAMPO_SERVICIO) errores.nombre = ERROR_NOMBRE_LARGO
  if (errores.cliente || errores.nombre) return { errores }
  return { datos: { cliente, nombre } }
}

/** Etiqueta con la que se muestra un servicio: «Cliente – Nombre». */
export function etiquetaServicio(servicio: DatosServicio): string {
  return `${servicio.cliente} – ${servicio.nombre}`
}

function comparar(a: string, b: string): number {
  return a.localeCompare(b, 'es', { sensitivity: 'base' })
}

function porClienteYNombre(a: Servicio, b: Servicio): number {
  return comparar(a.cliente, b.cliente) || comparar(a.nombre, b.nombre)
}

// Servicios del usuario, compartidos por la barra lateral y las páginas de la
// sección: lo que se crea, edita o borra se ve en todas sin recargar. Si una
// acción falla, guarda el mensaje en `error` y deja la lista como estaba.
export const useTiendaServicios = defineStore('servicios', () => {
  const servicios = ref<Servicio[]>([])
  const cargando = ref(false)
  const error = ref<string | null>(null)

  async function ejecutar<T>(accion: () => Promise<T>): Promise<T | null> {
    error.value = null
    try {
      return await accion()
    } catch (motivo) {
      error.value = (motivo as Error).message
      return null
    }
  }

  function colocar(servicio: Servicio): void {
    servicios.value = [...servicios.value.filter((s) => s.id !== servicio.id), servicio].sort(
      porClienteYNombre,
    )
  }

  function quitar(id: number): void {
    servicios.value = servicios.value.filter((s) => s.id !== id)
  }

  async function cargar(): Promise<void> {
    cargando.value = true
    await ejecutar(async () => {
      servicios.value = await listarServicios()
    })
    cargando.value = false
  }

  /** Trae un servicio y lo incorpora a la lista; `null` si no existe (sin
   * error) o si la API falla (con el error). */
  async function obtener(id: number): Promise<Servicio | null> {
    error.value = null
    try {
      const servicio = await obtenerServicio(id)
      colocar(servicio)
      return servicio
    } catch (motivo) {
      if (motivo instanceof ErrorApi && motivo.estado === 404) quitar(id)
      else error.value = (motivo as Error).message
      return null
    }
  }

  function crear(datos: DatosServicio): Promise<Servicio | null> {
    return ejecutar(async () => {
      const servicio = await crearServicio(datos)
      colocar(servicio)
      return servicio
    })
  }

  async function actualizar(id: number, datos: DatosServicio): Promise<boolean> {
    const resultado = await ejecutar(async () => {
      colocar(await actualizarServicio(id, datos))
      return true
    })
    return resultado === true
  }

  async function eliminar(id: number): Promise<boolean> {
    const resultado = await ejecutar(async () => {
      await eliminarServicio(id)
      quitar(id)
      return true
    })
    return resultado === true
  }

  return { servicios, cargando, error, cargar, obtener, crear, actualizar, eliminar }
})
