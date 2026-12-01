import { defineStore } from 'pinia'
import { ref } from 'vue'

import { clienteApi } from '@/api/cliente'
import type {
  DatosEdicionSubtarea,
  DatosHibernacion,
  DatosSubtarea,
  DatosTarea,
  DatosVinculacion,
  ElementoCatalogo,
  Tarea,
} from '@/api/tipos'
import { useTiendaFoco } from '@/stores/foco'

export const useTiendaTareas = defineStore('tareas', () => {
  const tareas = ref<Tarea[]>([])
  const cargando = ref(false)
  const error = ref<string | null>(null)
  // Nombres de los catálogos compartidos, para sugerirlos en el formulario.
  const etiquetas = ref<string[]>([])
  const personas = ref<string[]>([])
  const subestados = ref<string[]>([])

  async function cargar(): Promise<void> {
    cargando.value = true
    error.value = null
    try {
      tareas.value = await clienteApi.obtener<Tarea[]>('/tareas')
    } catch (motivo) {
      error.value = (motivo as Error).message
    } finally {
      cargando.value = false
    }
  }

  // Los catálogos solo alimentan sugerencias: si fallan se conservan los que
  // ya hubiera, sin bloquear el listado ni el guardado de la tarea.
  async function cargarCatalogos(): Promise<void> {
    await Promise.all([cargarEtiquetasYPersonas(), cargarSubestados()])
  }

  async function cargarEtiquetasYPersonas(): Promise<void> {
    try {
      const [listaEtiquetas, listaPersonas] = await Promise.all([
        clienteApi.obtener<ElementoCatalogo[]>('/etiquetas'),
        clienteApi.obtener<ElementoCatalogo[]>('/personas'),
      ])
      etiquetas.value = listaEtiquetas.map((elemento) => elemento.nombre)
      personas.value = listaPersonas.map((elemento) => elemento.nombre)
    } catch {
      // Sin sugerencias nuevas; el formulario sigue permitiendo escribirlas.
    }
  }

  // Aparte, para que un fallo de los subestados no deje sin etiquetas ni personas.
  async function cargarSubestados(): Promise<void> {
    try {
      const lista = await clienteApi.obtener<ElementoCatalogo[]>('/subestados')
      subestados.value = lista.map((elemento) => elemento.nombre)
    } catch {
      // Igual que con los demás catálogos: se conservan los que hubiera.
    }
  }

  // Devuelve la tarea creada, p. ej. para colocarla después en un estado.
  async function crear(datos: DatosTarea): Promise<Tarea> {
    const tarea = await clienteApi.crear<Tarea>('/tareas', datos)
    tareas.value.push(tarea)
    // Guardar puede haber dado de alta etiquetas o personas nuevas.
    await cargarCatalogos()
    return tarea
  }

  async function actualizar(id: number, datos: DatosTarea): Promise<void> {
    const tarea = await clienteApi.actualizar<Tarea>(`/tareas/${id}`, datos)
    const indice = tareas.value.findIndex((t) => t.id === id)
    if (indice !== -1) tareas.value[indice] = tarea
    await cargarCatalogos()
  }

  // Cambia solo la fecha de vencimiento (`YYYY-MM-DDTHH:MM:SS`), p. ej. al
  // arrastrar la tarea a otro día del calendario. Sin formulario donde mostrar el
  // fallo: si la API falla se guarda el mensaje en `error`, la tarea se queda
  // como estaba y devuelve `false`.
  async function cambiarVencimiento(id: number, fechaVencimiento: string): Promise<boolean> {
    error.value = null
    try {
      const tarea = await clienteApi.parchear<Tarea>(`/tareas/${id}/vencimiento`, {
        fecha_vencimiento: fechaVencimiento,
      })
      const indice = tareas.value.findIndex((t) => t.id === id)
      if (indice !== -1) tareas.value[indice] = tarea
      return true
    } catch (motivo) {
      error.value = motivo instanceof Error ? motivo.message : String(motivo)
      return false
    }
  }

  // Cambia la tarea entre pendiente y completada. Se invoca desde un botón de
  // la tabla, sin formulario donde mostrar el fallo: si la API falla se guarda
  // el mensaje en `error` y la lista se queda como estaba.
  async function alternarCompletada(id: number): Promise<void> {
    const actual = tareas.value.find((t) => t.id === id)
    if (!actual) return
    error.value = null
    try {
      const tarea = await clienteApi.parchear<Tarea>(`/tareas/${id}/completada`, {
        completada: !actual.completada,
      })
      const indice = tareas.value.findIndex((t) => t.id === id)
      if (indice !== -1) tareas.value[indice] = tarea
    } catch (motivo) {
      error.value = (motivo as Error).message
    }
  }

  function reemplazarTarea(tarea: Tarea): void {
    const indice = tareas.value.findIndex((t) => t.id === tarea.id)
    if (indice !== -1) tareas.value[indice] = tarea
  }

  // Hiberna la tarea (para su reloj) con un comentario opcional, que la API
  // guarda como un comentario más de la tarea. Reanudar la despierta y la API
  // corre su vencimiento lo que estuvo hibernada. Se reemplaza la tarea con la
  // respuesta; si falla, guardan el mensaje en `error`, la lista se queda como
  // estaba y devuelven `false`.
  async function hibernar(id: number, comentario: string | null): Promise<boolean> {
    error.value = null
    try {
      const cuerpo: DatosHibernacion = { comentario }
      reemplazarTarea(await clienteApi.crear<Tarea>(`/tareas/${id}/hibernar`, cuerpo))
      return true
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
  }

  async function reanudar(id: number): Promise<boolean> {
    error.value = null
    try {
      reemplazarTarea(await clienteApi.crear<Tarea>(`/tareas/${id}/reanudar`, null))
      return true
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
  }

  // Los vínculos entre tareas son simétricos, pero la API solo devuelve la
  // tarea {id}: tras reemplazarla, cada una de las demás tiene a {id} entre sus
  // vinculadas si y solo si {id} la tiene a ella (en orden ascendente).
  function reflejarVinculadas(tarea: Tarea): void {
    reemplazarTarea(tarea)
    for (const otra of tareas.value) {
      if (otra.id === tarea.id) continue
      const debeTenerla = tarea.vinculadas.includes(otra.id)
      if (debeTenerla === otra.vinculadas.includes(tarea.id)) continue
      otra.vinculadas = debeTenerla
        ? [...otra.vinculadas, tarea.id].sort((a, b) => a - b)
        : otra.vinculadas.filter((id) => id !== tarea.id)
    }
  }

  // Vincula la tarea con varias a la vez (desde el detalle) o quita un vínculo.
  // Si la API falla guardan el mensaje en `error`, la lista se queda como estaba
  // y devuelven `false`.
  async function vincularTareas(id: number, ids: number[]): Promise<boolean> {
    error.value = null
    try {
      const cuerpo: DatosVinculacion = { ids }
      reflejarVinculadas(await clienteApi.crear<Tarea>(`/tareas/${id}/vinculadas`, cuerpo))
      return true
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
  }

  async function desvincularTarea(id: number, otraId: number): Promise<boolean> {
    error.value = null
    try {
      reflejarVinculadas(await clienteApi.eliminar<Tarea>(`/tareas/${id}/vinculadas/${otraId}`))
      return true
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
  }

  // Mueve la tarea a otro estado de su grupo (desde el tablero). Se reemplaza
  // con la respuesta, sin cambio optimista; si falla, guarda el mensaje en
  // `error`, la tarea se queda donde estaba y devuelve `false`.
  async function cambiarEstadoTarea(idTarea: number, idEstado: number): Promise<boolean> {
    error.value = null
    try {
      reemplazarTarea(
        await clienteApi.parchear<Tarea>(`/tareas/${idTarea}/estado`, { estado_id: idEstado }),
      )
      return true
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
  }

  // Cambia solo el subestado de la tarea (`null` lo quita), desde el tablero.
  // Como `cambiarEstadoTarea`: se reemplaza con la respuesta y, si falla, guarda
  // el mensaje en `error`, la tarea se queda como estaba y devuelve `false`.
  async function cambiarSubestadoTarea(
    idTarea: number,
    subestado: string | null,
  ): Promise<boolean> {
    error.value = null
    try {
      reemplazarTarea(
        await clienteApi.parchear<Tarea>(`/tareas/${idTarea}/subestado`, { subestado }),
      )
      return true
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
  }

  // Borra la tarea (con sus subtareas y comentarios). Como las acciones de
  // subtareas, si la API falla guarda el mensaje en `error`, la lista se queda
  // como estaba y devuelve `false`.
  async function eliminarTarea(id: number): Promise<boolean> {
    error.value = null
    try {
      await clienteApi.eliminar<void>(`/tareas/${id}`)
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
    tareas.value = tareas.value.filter((tarea) => tarea.id !== id)
    // El servidor quita el foco si era esta tarea o una de sus subtareas.
    useTiendaFoco().olvidarTarea(id)
    return true
  }

  // Los comentarios de una subtarea se cargan y guardan en su propio
  // componente; este ajusta el número que muestra la lista de subtareas sin
  // volver a pedir la tarea.
  function fijarComentariosSubtarea(idTarea: number, idSubtarea: number, total: number): void {
    const subtarea = tareas.value
      .find((t) => t.id === idTarea)
      ?.subtareas.find((s) => s.id === idSubtarea)
    if (subtarea) subtarea.comentarios = total
  }

  // Las acciones de subtareas se lanzan desde el detalle de la tarea. Como
  // `alternarCompletada`, si la API falla guardan el mensaje en `error` y la
  // tarea se queda como estaba; devuelven `true` si la operación se hizo, para
  // que el formulario sepa si limpiarse.
  async function crearSubtarea(idTarea: number, datos: DatosSubtarea): Promise<boolean> {
    error.value = null
    try {
      reemplazarTarea(await clienteApi.crear<Tarea>(`/tareas/${idTarea}/subtareas`, datos))
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
    // La persona asignada puede ser nueva en el catálogo.
    await cargarCatalogos()
    return true
  }

  async function editarSubtarea(
    idTarea: number,
    idSubtarea: number,
    datos: DatosEdicionSubtarea,
  ): Promise<boolean> {
    error.value = null
    try {
      reemplazarTarea(
        await clienteApi.actualizar<Tarea>(`/tareas/${idTarea}/subtareas/${idSubtarea}`, datos),
      )
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
    // Como al crearla, la persona asignada puede ser nueva en el catálogo.
    await cargarCatalogos()
    return true
  }

  async function alternarSubtarea(idTarea: number, idSubtarea: number): Promise<boolean> {
    const subtarea = tareas.value
      .find((t) => t.id === idTarea)
      ?.subtareas.find((s) => s.id === idSubtarea)
    if (!subtarea) return false
    error.value = null
    try {
      reemplazarTarea(
        await clienteApi.parchear<Tarea>(`/tareas/${idTarea}/subtareas/${idSubtarea}/resuelta`, {
          resuelta: !subtarea.resuelta,
        }),
      )
      return true
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
  }

  async function eliminarSubtarea(idTarea: number, idSubtarea: number): Promise<boolean> {
    error.value = null
    try {
      reemplazarTarea(
        await clienteApi.eliminar<Tarea>(`/tareas/${idTarea}/subtareas/${idSubtarea}`),
      )
      useTiendaFoco().olvidarSubtarea(idSubtarea)
      return true
    } catch (motivo) {
      error.value = (motivo as Error).message
      return false
    }
  }

  return {
    tareas,
    cambiarVencimiento,
    cargando,
    error,
    etiquetas,
    personas,
    subestados,
    cargar,
    cargarCatalogos,
    crear,
    actualizar,
    alternarCompletada,
    hibernar,
    reanudar,
    cambiarEstadoTarea,
    cambiarSubestadoTarea,
    vincularTareas,
    desvincularTarea,
    eliminarTarea,
    fijarComentariosSubtarea,
    crearSubtarea,
    editarSubtarea,
    alternarSubtarea,
    eliminarSubtarea,
  }
})
