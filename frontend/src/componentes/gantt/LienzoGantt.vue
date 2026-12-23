<script setup lang="ts">
import '@svar-ui/vue-gantt/all.css'
// Iconos de SVAR servidos desde la app (sin pedir nada a cdn.svar.dev).
import '@/assets/fuentes/wx-icons/wx-icons.css'

import {
  ContextMenu,
  Editor,
  Gantt,
  getDefaultColumns,
  getEditorItems,
  Toolbar,
  Willow,
  WillowDark,
  type IApi,
  type ILink,
  type ITask,
} from '@svar-ui/vue-gantt'
import { computed, provide, shallowRef, useTemplateRef, watch } from 'vue'

import type { ColoresGantt, ContenidoGantt, EnlaceGantt, TareaGantt } from '@/api/tipos'
import {
  aContenido,
  aEnlacesSvar,
  aTareasSvar,
  claseFinDeSemana,
  cssSubtareas,
  formatearFechaSvar,
  idsBarrasSubtarea,
  variablesColores,
} from '@/lib/gantt'
import { crearLocaleGantt } from '@/lib/localeGantt'
import PlantillaBarraGantt from './PlantillaBarraGantt.vue'

// El diagrama de SVAR con su barra de herramientas, menú contextual y editor
// lateral, en español y con el tema claro u oscuro de la aplicación. Recibe las
// tareas y enlaces de la API solo al montarse (para recargar, quien lo usa lo
// vuelve a montar con otra `key`) y avisa de lo que pasa dentro:
// - `listo`: el contenido recién cargado, tal como lo tiene SVAR (la referencia
//   para saber si hay cambios sin guardar).
// - `cambio`: el contenido tras cada acción que modifica el diagrama.
// Expone `contenido()` (cuerpo del PUT), `anadirTarea()`, `acercar()` y `alejar()`.
// Con `mostrarAvance`, cada barra muestra su % de avance junto al nombre
// (plantilla PlantillaBarraGantt); sin él, SVAR dibuja su contenido por defecto.
// Los `colores` (uno por tipo de barra) se aplican al momento, sin volver a
// montar SVAR: son variables CSS en la raíz y, para las subtareas, reglas por
// barra que se rehacen tras cada cambio del diagrama.
const props = defineProps<{
  tareas: TareaGantt[]
  enlaces: EnlaceGantt[]
  oscuro: boolean
  colores: ColoresGantt
  mostrarAvance?: boolean
}>()

const emit = defineEmits<{
  listo: [contenido: ContenidoGantt]
  cambio: [contenido: ContenidoGantt]
}>()

// Los componentes de SVAR toman sus textos de aquí (ver localeGantt.ts).
provide('wx-i18n', crearLocaleGantt())

/** Acciones de SVAR que cambian lo que se guarda. */
const ACCIONES_QUE_MODIFICAN = [
  'add-task',
  'update-task',
  'delete-task',
  'move-task',
  'copy-task',
  'indent-task',
  'add-link',
  'update-link',
  'delete-link',
  'undo',
  'redo',
] as const

// Escala de dos filas (mes y día); el zoom (Ctrl + rueda o los botones de la
// cabecera) pasa por semanas, meses, trimestres y años.
const ESCALAS = [
  { unit: 'month', step: 1, format: '%F %Y' },
  { unit: 'day', step: 1, format: '%j' },
]

// SVAR escribe las fechas de la tabla y del editor como dd-mm-aaaa sin mirar
// el idioma; aquí van como en el resto de la aplicación (dd/mm/aaaa).
const FORMATO_FECHA = '%d/%m/%Y'

const COLUMNAS = getDefaultColumns().map((columna) =>
  columna.id === 'start' ? { ...columna, template: formatearFechaSvar } : columna,
)

// Lo que no se guarda (la descripción) no se ofrece en el editor.
const ELEMENTOS_EDITOR = getEditorItems()
  .filter((elemento) => elemento.key !== 'details')
  .map((elemento) =>
    elemento.comp === 'date'
      ? { ...elemento, config: { ...elemento.config, format: FORMATO_FECHA } }
      : elemento,
  )

// Datos con los que arranca SVAR. Solo se sustituyen al cambiar de tema (ver
// abajo); SVAR reinicia su estado si cambian, así que no se recalculan.
const datos = shallowRef<{ tasks: ITask[]; links: ILink[] }>({
  tasks: aTareasSvar(props.tareas),
  links: aEnlacesSvar(props.enlaces),
})

const api = shallowRef<IApi | null>(null)
let cargado = false

const estiloColores = computed(() => variablesColores(props.colores))
const barrasSubtarea = shallowRef<string[]>(idsBarrasSubtarea(datos.value.tasks))
const estiloSubtareas = computed(() => cssSubtareas(barrasSubtarea.value))

function tareasActuales(): Partial<ITask>[] {
  return api.value ? (api.value.serialize() ?? []) : datos.value.tasks
}

function contenido(): ContenidoGantt {
  const actual = api.value
  if (!actual) return aContenido(datos.value.tasks, datos.value.links)
  return aContenido(actual.serialize() ?? [], actual.serialize({ data: 'links' }) ?? [])
}

function avisar(evento: 'listo' | 'cambio'): void {
  barrasSubtarea.value = idsBarrasSubtarea(tareasActuales())
  if (evento === 'listo') emit('listo', contenido())
  else emit('cambio', contenido())
}

function iniciar(nueva: IApi): void {
  api.value = nueva
  for (const accion of ACCIONES_QUE_MODIFICAN) {
    nueva.on(accion, (evento: unknown) => {
      // Mientras se arrastra una barra llegan actualizaciones intermedias.
      if ((evento as { inProgress?: boolean } | undefined)?.inProgress) return
      // SVAR avisa tras aplicar la acción; se lee en la siguiente microtarea
      // por si la acción encadena otras (p. ej. recalcular las tareas resumen).
      void Promise.resolve().then(() => avisar('cambio'))
    })
  }
  avisar(cargado ? 'cambio' : 'listo')
  cargado = true
}

// Willow y WillowDark son componentes distintos: cambiar de tema vuelve a
// montar el diagrama. Antes se guarda lo que tiene SVAR (con sus ids, también
// los temporales de las tareas nuevas) para que no se pierdan los cambios.
watch(
  () => props.oscuro,
  () => {
    const actual = api.value
    if (!actual) return
    const tareas = (actual.serialize() ?? []) as ITask[]
    datos.value = {
      tasks: tareas.map(({ id, text, start, end, progress, type, parent, open }) => ({
        id,
        text,
        start,
        end,
        progress,
        type,
        parent,
        open,
      })),
      links: (actual.serialize({ data: 'links' }) ?? []).map(({ id, source, target, type }) => ({
        id,
        source,
        target,
        type,
      })),
    }
    api.value = null
  },
)

function hoy(): Date {
  const ahora = new Date()
  return new Date(ahora.getFullYear(), ahora.getMonth(), ahora.getDate())
}

/** Añade una tarea de un día que empieza hoy (la del estado vacío). */
function anadirTarea(): void {
  const inicio = hoy()
  const fin = new Date(inicio.getFullYear(), inicio.getMonth(), inicio.getDate() + 1)
  void api.value?.exec('add-task', {
    task: { text: 'Nueva tarea', type: 'task', start: inicio, end: fin, progress: 0 },
    show: true,
    select: true,
  })
}

function acercar(): void {
  void api.value?.exec('zoom-scale', { dir: 1 })
}

function alejar(): void {
  void api.value?.exec('zoom-scale', { dir: -1 })
}

// --- Ajuste para la captura («Snapshot») -----------------------------------------
// Aleja el zoom paso a paso hasta que el proyecto entero (de la primera a la
// última barra, con hueco para las etiquetas) cabe en el ancho visible y lo
// lleva al principio del proyecto. Devuelve la función que deja el
// zoom y el desplazamiento como estaban: la escala se restaura de una vez con
// el store de SVAR (deshacer los pasos no vuelve al mismo punto, porque al
// cambiar de escala SVAR recalcula el ancho de celda). El zoom no cuenta como
// cambio del diagrama.
const MAXIMO_PASOS_ZOOM = 40
/** Hueco antes de la primera barra y después de la última (para su etiqueta). */
const MARGEN_INICIO = 40
const MARGEN_FIN = 240
const raiz = useTemplateRef<HTMLElement>('raiz')

/** Lo que cambia el zoom de SVAR (ver `changeScale` en @svar-ui/gantt-store). */
interface EscalaSvar {
  zoom: { level: number }
  scales: unknown
  cellWidth: number
  _cellWidth?: number
}

function esperarPintado(): Promise<void> {
  return new Promise((resolver) =>
    requestAnimationFrame(() => requestAnimationFrame(() => resolver())),
  )
}

/** Primera y última posición (px) de las barras del proyecto en el cronograma.
 * SVAR deja margen antes y después del proyecto, así que el ancho total del
 * cronograma no sirve: solo cabría a escala de años. */
function tramoProyecto(actual: IApi): { inicio: number; fin: number } | null {
  const barras = (actual.getState() as unknown as { _tasks?: { $x?: number; $w?: number }[] })
    ._tasks
  const medidas = (barras ?? []).filter(
    (barra): barra is { $x: number; $w: number } =>
      typeof barra.$x === 'number' && typeof barra.$w === 'number',
  )
  if (medidas.length === 0) return null
  return {
    inicio: Math.min(...medidas.map((barra) => barra.$x)),
    fin: Math.max(...medidas.map((barra) => barra.$x + barra.$w)),
  }
}

function claveEscala(actual: IApi): string {
  const { zoom, cellWidth } = actual.getState() as unknown as EscalaSvar
  return `${zoom.level}/${cellWidth}`
}

async function ajustarParaCaptura(): Promise<() => Promise<void>> {
  const actual = api.value
  const cronograma = raiz.value?.querySelector<HTMLElement>('.wx-chart')
  if (!actual || !cronograma) return async () => {}
  const estado = actual.getState() as unknown as EscalaSvar & { scrollLeft: number }
  // Copia: el zoom de SVAR es un objeto que podría cambiar en el sitio.
  const escala: EscalaSvar = {
    zoom: { ...estado.zoom },
    scales: estado.scales,
    cellWidth: estado.cellWidth,
    _cellWidth: estado._cellWidth,
  }
  const desplazamiento = estado.scrollLeft
  let alejado = false

  const cabe = () => {
    const tramo = tramoProyecto(actual)
    return !tramo || tramo.fin - tramo.inicio + MARGEN_INICIO + MARGEN_FIN <= cronograma.clientWidth
  }
  for (let paso = 0; paso < MAXIMO_PASOS_ZOOM; paso++) {
    if (cabe()) break
    const antes = claveEscala(actual)
    await actual.exec('zoom-scale', { dir: -1, offset: 0 })
    await esperarPintado()
    alejado = true
    // Al cambiar de escala las celdas se agrandan y el ancho puede no bajar en
    // ese paso: solo se para cuando el zoom ya no cambia (el más alejado).
    if (claveEscala(actual) === antes) break
  }
  // El cronograma empieza un poco antes de la primera barra.
  const tramo = tramoProyecto(actual)
  await actual.exec('scroll-chart', { left: Math.max(0, (tramo?.inicio ?? 0) - MARGEN_INICIO) })
  await esperarPintado()

  return async () => {
    if (alejado) {
      actual.getStores().data.setState(escala as never)
      await esperarPintado()
    }
    await actual.exec('scroll-chart', { left: desplazamiento })
    await esperarPintado()
  }
}

defineExpose({ contenido, anadirTarea, acercar, alejar, ajustarParaCaptura })
</script>

<template>
  <div
    ref="raiz"
    class="lienzo-gantt h-full min-h-0"
    data-testid="lienzo-gantt"
    :style="estiloColores"
  >
    <component :is="'style'" data-testid="estilo-subtareas">{{ estiloSubtareas }}</component>
    <component :is="props.oscuro ? WillowDark : Willow" :fonts="false">
      <div class="flex h-full min-h-0 flex-col">
        <div class="barra-gantt border-b">
          <Toolbar :api="api" />
        </div>
        <div class="relative min-h-0 flex-1">
          <ContextMenu :api="api">
            <Gantt
              :init="iniciar"
              :tasks="datos.tasks"
              :links="datos.links"
              :scales="ESCALAS"
              :columns="COLUMNAS"
              :cell-width="44"
              :zoom="true"
              :undo="true"
              :inclusive-end="true"
              :cell-height="36"
              :scale-height="32"
              :highlight-time="claseFinDeSemana"
              :task-template="props.mostrarAvance ? PlantillaBarraGantt : undefined"
            />
          </ContextMenu>
          <Editor :api="api" :items="ELEMENTOS_EDITOR" />
        </div>
      </div>
    </component>
  </div>
</template>

<style scoped>
/* Tipografía y colores de la aplicación sobre los temas de SVAR: la misma
   fuente, las superficies de tarjeta y los bordes de los tokens. */
.lienzo-gantt :deep(.wx-theme) {
  --wx-font-family: var(--default-font-family, ui-sans-serif, system-ui, sans-serif);
  --wx-font-size: 13px;
  --wx-background: var(--card);
  --wx-color-font: var(--card-foreground);
  --wx-color-font-alt: var(--muted-foreground);
  --wx-border-color: var(--border);
  --wx-gantt-border-color: var(--border);
  --wx-table-header-background: var(--muted);
  --wx-gantt-holiday-background: color-mix(in oklab, var(--muted) 70%, var(--card));
  --wx-gantt-select-color: color-mix(in oklab, var(--muted) 85%, var(--card));
  --wx-radius-major: var(--radius);
  --wx-gantt-bar-border-radius: 6px;
  /* Colores del diagrama (variables de la raíz, ver variablesColores); el
     relleno del progreso y el borde son el mismo color oscurecido. */
  --wx-gantt-task-color: var(--gantt-color-tarea);
  --wx-gantt-task-fill-color: color-mix(in srgb, var(--gantt-color-tarea) 78%, black);
  --wx-gantt-task-border-color: color-mix(in srgb, var(--gantt-color-tarea) 78%, black);
  --wx-gantt-summary-color: var(--gantt-color-resumen);
  --wx-gantt-summary-fill-color: color-mix(in srgb, var(--gantt-color-resumen) 78%, black);
  --wx-gantt-summary-border-color: color-mix(in srgb, var(--gantt-color-resumen) 78%, black);
  --wx-gantt-milestone-color: var(--gantt-color-hito);
  height: 100%;
}
/* SVAR dibuja la cuadrícula del diagrama con el color hexadecimal de esta
   variable (no admite oklch ni var()): el de --border en claro; en oscuro se
   deja el de WillowDark. */
.lienzo-gantt :deep(.wx-willow-theme) {
  --wx-gantt-border: 1px solid #dcdee4;
}
.lienzo-gantt :deep(.wx-toolbar) {
  background: var(--card);
}
</style>
