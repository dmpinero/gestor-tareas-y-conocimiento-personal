import { defineStore } from 'pinia'
import { ref } from 'vue'

import { crearPersona, eliminarPersona, listarPersonas, renombrarPersona } from '@/api/personas'
import type { Persona } from '@/api/tipos'

/** Orden de la API: por nombre, sin distinguir mayúsculas ni acentos. */
export function porNombre(a: Persona, b: Persona): number {
  return a.nombre.localeCompare(b.nombre, 'es', { sensitivity: 'base' })
}

// Catálogo de personas, compartido por la sección «Personas» y la página de cada
// servicio (donde se asocian). Es el mismo catálogo que usan las tareas, que lo
// vuelven a leer al abrir su pantalla. Si una acción falla, guarda el mensaje en
// `error` y deja la lista como estaba.
export const useTiendaPersonas = defineStore('personas', () => {
  const personas = ref<Persona[]>([])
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

  async function cargar(): Promise<void> {
    cargando.value = true
    await ejecutar(async () => {
      personas.value = await listarPersonas()
    })
    cargando.value = false
  }

  function crear(nombre: string): Promise<Persona | null> {
    return ejecutar(async () => {
      const persona = await crearPersona(nombre)
      personas.value = [...personas.value, persona].sort(porNombre)
      return persona
    })
  }

  async function renombrar(id: number, nombre: string): Promise<boolean> {
    const resultado = await ejecutar(async () => {
      const persona = await renombrarPersona(id, nombre)
      personas.value = personas.value.map((p) => (p.id === id ? persona : p)).sort(porNombre)
      return true
    })
    return resultado === true
  }

  async function eliminar(id: number): Promise<boolean> {
    const resultado = await ejecutar(async () => {
      await eliminarPersona(id)
      personas.value = personas.value.filter((p) => p.id !== id)
      return true
    })
    return resultado === true
  }

  return { personas, cargando, error, cargar, crear, renombrar, eliminar }
})
