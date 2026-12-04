import type { ILink, ITask, TID, TLinkType } from '@svar-ui/vue-gantt'

import type {
  ColoresGantt,
  ContenidoGantt,
  DatosDiagramaGantt,
  EnlaceGantt,
  TareaContenidoGantt,
  TareaGantt,
  TipoEnlaceGantt,
  TipoTareaGantt,
} from '@/api/tipos'
import { dosCifras } from '@/lib/fechas'

// Traducción entre los diagramas de la API y el componente Gantt de SVAR.
//
// - La API guarda días ("YYYY-MM-DD") con `fin` incluido: una tarea de un día
//   tiene `inicio == fin`. SVAR trabaja con `Date` y su `end` es exclusivo (el
//   día siguiente al último), así que al cargar se suma un día y al guardar se
//   resta. Un hito es un punto: en ambos lados empieza y termina el mismo día.
// - En SVAR las tareas del primer nivel tienen `parent: 0`; en la API, null.
// - Al guardar, el id de SVAR (numérico al cargar, `temp://…` en las nuevas)
//   es la `clave` de la tarea, y `padre`, `origen` y `destino` la referencian.

const TIPO_TAREA_A_SVAR: Record<TipoTareaGantt, string> = {
  tarea: 'task',
  resumen: 'summary',
  hito: 'milestone',
}

const TIPO_ENLACE_A_SVAR: Record<TipoEnlaceGantt, TLinkType> = {
  fin_inicio: 'e2s',
  inicio_inicio: 's2s',
  fin_fin: 'e2e',
  inicio_fin: 's2e',
}

function invertir<K extends string, V extends string>(registro: Record<K, V>): Record<V, K> {
  return Object.fromEntries(Object.entries(registro).map(([k, v]) => [v, k])) as Record<V, K>
}

const TIPO_TAREA_DESDE_SVAR = invertir(TIPO_TAREA_A_SVAR)
const TIPO_ENLACE_DESDE_SVAR = invertir(TIPO_ENLACE_A_SVAR)

export const MAX_NOMBRE_DIAGRAMA = 200
export const MAX_DESCRIPCION_DIAGRAMA = 1000
export const ERROR_NOMBRE_DIAGRAMA_OBLIGATORIO = 'El nombre es obligatorio.'
export const ERROR_NOMBRE_DIAGRAMA_LARGO = `El nombre no puede superar los ${MAX_NOMBRE_DIAGRAMA} caracteres.`
export const ERROR_DESCRIPCION_DIAGRAMA_LARGA = `La descripción no puede superar los ${MAX_DESCRIPCION_DIAGRAMA} caracteres.`
export const ERROR_TAREA_SIN_NOMBRE = 'Todas las tareas tienen que tener nombre.'

// --- Fechas de día ------------------------------------------------------------

/** "YYYY-MM-DD" como `Date` a medianoche local. */
export function textoAFecha(texto: string): Date {
  const [anio, mes, dia] = texto.split('-').map(Number) as [number, number, number]
  return new Date(anio, mes - 1, dia)
}

/** Día local de un `Date` como "YYYY-MM-DD" (descarta la hora). */
export function fechaATexto(fecha: Date): string {
  return `${fecha.getFullYear()}-${dosCifras(fecha.getMonth() + 1)}-${dosCifras(fecha.getDate())}`
}

function sumarDias(fecha: Date, dias: number): Date {
  return new Date(fecha.getFullYear(), fecha.getMonth(), fecha.getDate() + dias)
}

/** "YYYY-MM-DD" como "dd/mm/aaaa"; «—» si no hay fecha. */
export function formatearDia(texto: string | null): string {
  if (!texto) return '—'
  const [anio, mes, dia] = texto.split('-')
  return `${dia}/${mes}/${anio}`
}

/** `Date` como "dd/mm/aaaa" (columnas de fecha del diagrama); vacío si no hay. */
export function formatearFechaSvar(fecha: Date | null | undefined): string {
  if (!fecha) return ''
  return `${dosCifras(fecha.getDate())}/${dosCifras(fecha.getMonth() + 1)}/${fecha.getFullYear()}`
}

// --- API → SVAR ---------------------------------------------------------------

export function aTareasSvar(tareas: TareaGantt[]): ITask[] {
  return tareas.map((tarea) => {
    const inicio = textoAFecha(tarea.inicio)
    const fin = tarea.tipo === 'hito' ? inicio : sumarDias(textoAFecha(tarea.fin), 1)
    return {
      id: tarea.id,
      text: tarea.texto,
      start: inicio,
      end: fin,
      progress: tarea.progreso,
      type: TIPO_TAREA_A_SVAR[tarea.tipo],
      parent: tarea.padre ?? 0,
      open: true,
    }
  })
}

export function aEnlacesSvar(enlaces: EnlaceGantt[]): ILink[] {
  return enlaces.map((enlace) => ({
    id: enlace.id,
    source: enlace.origen,
    target: enlace.destino,
    type: TIPO_ENLACE_A_SVAR[enlace.tipo],
  }))
}

// --- SVAR → API ---------------------------------------------------------------

function clave(id: TID | undefined): string | null {
  return id === undefined || id === null || id === 0 ? null : String(id)
}

function aTareaContenido(tarea: Partial<ITask>): TareaContenidoGantt {
  const tipo = TIPO_TAREA_DESDE_SVAR[tarea.type ?? 'task'] ?? 'tarea'
  const inicio = tarea.start ?? tarea.end ?? new Date()
  // `end` exclusivo: el último día es el anterior, sin quedar antes del inicio.
  let fin = tarea.end ? sumarDias(tarea.end, -1) : inicio
  if (tipo === 'hito' || fin < inicio) fin = inicio
  const progreso = Math.round(Number(tarea.progress) || 0)
  return {
    clave: String(tarea.id),
    texto: (tarea.text ?? '').trim(),
    inicio: fechaATexto(inicio),
    fin: fechaATexto(fin),
    progreso: Math.min(100, Math.max(0, progreso)),
    tipo,
    padre: clave(tarea.parent),
  }
}

/**
 * Cuerpo de `PUT /gantt/{id}/contenido` a partir de las tareas de SVAR (en el
 * orden del árbol, como las da `api.serialize()`) y sus enlaces.
 */
export function aContenido(tareas: Partial<ITask>[], enlaces: ILink[]): ContenidoGantt {
  return {
    tareas: tareas.map(aTareaContenido),
    enlaces: enlaces.map((enlace) => ({
      origen: String(enlace.source),
      destino: String(enlace.target),
      tipo: TIPO_ENLACE_DESDE_SVAR[enlace.type],
    })),
  }
}

/** Huella comparable del contenido, para saber si hay cambios sin guardar. */
export function firmaContenido(contenido: ContenidoGantt): string {
  return JSON.stringify(contenido)
}

/** Lo que la API rechazaría y conviene avisar antes, en español. */
export function validarContenido(contenido: ContenidoGantt): string | null {
  if (contenido.tareas.some((tarea) => !tarea.texto)) return ERROR_TAREA_SIN_NOMBRE
  return null
}

// --- Datos del diagrama -------------------------------------------------------

export interface ErroresDiagrama {
  nombre?: string
  descripcion?: string
}

export function validarDiagrama(valores: {
  nombre: string
  descripcion: string | null
}): { datos: DatosDiagramaGantt } | { errores: ErroresDiagrama } {
  const nombre = valores.nombre.trim()
  const descripcion = (valores.descripcion ?? '').trim()
  const errores: ErroresDiagrama = {}
  if (!nombre) errores.nombre = ERROR_NOMBRE_DIAGRAMA_OBLIGATORIO
  else if (nombre.length > MAX_NOMBRE_DIAGRAMA) errores.nombre = ERROR_NOMBRE_DIAGRAMA_LARGO
  if (descripcion.length > MAX_DESCRIPCION_DIAGRAMA)
    errores.descripcion = ERROR_DESCRIPCION_DIAGRAMA_LARGA
  if (errores.nombre || errores.descripcion) return { errores }
  return { datos: { nombre, descripcion: descripcion || null } }
}

// --- Aspecto del diagrama -------------------------------------------------------

/** Colores con los que nace un diagrama (los mismos que pone la API). */
export const COLORES_GANTT_POR_DEFECTO: Readonly<ColoresGantt> = Object.freeze({
  tarea: '#3b82f6',
  subtarea: '#0ea5e9',
  resumen: '#059669',
  hito: '#9333ea',
})

/** Variables CSS con los colores del diagrama; las lee la hoja de LienzoGantt. */
export function variablesColores(colores: ColoresGantt): Record<string, string> {
  return {
    '--gantt-color-tarea': colores.tarea,
    '--gantt-color-subtarea': colores.subtarea,
    '--gantt-color-resumen': colores.resumen,
    '--gantt-color-hito': colores.hito,
  }
}

/**
 * Valor del atributo `data-task-id` de las barras de subtarea (tareas normales
 * con padre). SVAR escribe los ids numéricos tal cual y antepone «:» a los de
 * texto (los `temp://…` de las tareas nuevas).
 */
export function idsBarrasSubtarea(tareas: Partial<ITask>[]): string[] {
  return tareas
    .filter((tarea) => (tarea.type ?? 'task') === 'task' && clave(tarea.parent) !== null)
    .map((tarea) => (typeof tarea.id === 'string' ? `:${tarea.id}` : String(tarea.id)))
}

/** Reglas que pintan esas barras con el color de las subtareas. */
export function cssSubtareas(ids: string[]): string {
  return ids
    .map((id) => {
      const valor = id.replace(/["\\]/g, '\\$&')
      return (
        `.lienzo-gantt .wx-bar.wx-task[data-task-id="${valor}"] {` +
        ' --wx-gantt-task-color: var(--gantt-color-subtarea);' +
        ' --wx-gantt-task-fill-color: color-mix(in srgb, var(--gantt-color-subtarea) 78%, black);' +
        ' --wx-gantt-task-border-color: color-mix(in srgb, var(--gantt-color-subtarea) 78%, black);' +
        ' }'
      )
    })
    .join('\n')
}

/** Clase de SVAR para resaltar los sábados y domingos en la escala de días. */
export function claseFinDeSemana(fecha: Date, unidad: string): string {
  if (unidad !== 'day') return ''
  const dia = fecha.getDay()
  return dia === 0 || dia === 6 ? 'wx-weekend' : ''
}
