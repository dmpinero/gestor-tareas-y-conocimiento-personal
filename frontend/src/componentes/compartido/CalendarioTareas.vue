<script setup lang="ts">
import { ChevronLeft, ChevronRight, EyeOff, Link2, ListTree, MessageSquare } from '@lucide/vue'
import { createReusableTemplate, useElementSize } from '@vueuse/core'
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'

import type { Subtarea, Tarea } from '@/api/tipos'
import AvisoVencimiento from '@/componentes/compartido/AvisoVencimiento.vue'
import BotonFoco from '@/componentes/compartido/BotonFoco.vue'
import BotonHibernar from '@/componentes/compartido/BotonHibernar.vue'
import BotonSiguientes from '@/componentes/compartido/BotonSiguientes.vue'
import NombreRelacionado from '@/componentes/compartido/NombreRelacionado.vue'
import { Button } from '@/componentes/ui/button'
import { BORDE_PRIORIDAD, clavePrioridad } from '@/lib/coloresTarea'
import { dosCifras } from '@/lib/fechas'
import { instanteCongelado } from '@/lib/hibernacion'
import { useTiendaFoco } from '@/stores/foco'
import { useTiendaTareas } from '@/stores/tareas'

// Calendario mensual de las tareas: cada una va en el día de su vencimiento
// (fecha local tal cual llega de la API, sin convertir de zona; la hora solo se
// muestra). `tareas` llega ya filtrada y ordenada por quien lo usa. Las semanas
// empiezan en lunes. En un contenedor estrecho se muestra una agenda con los
// días del mes que tienen tareas. Las subtareas pendientes con vencimiento
// aparecen también, como entrada propia en su día. Abrir el detalle es cosa del
// padre.
const props = defineProps<{ tareas: Tarea[] }>()
const emit = defineEmits<{
  verDetalle: [id: number]
  verSubtarea: [idTarea: number, idSubtarea: number]
}>()

const LOCALE = 'es-ES'
const MAXIMO_VISIBLES = 3
// Por debajo de este ancho del contenedor (px) la cuadrícula no cabe.
const ANCHO_MINIMO_CUADRICULA = 640

const formatoMes = new Intl.DateTimeFormat(LOCALE, { month: 'long', year: 'numeric' })
const formatoDia = new Intl.DateTimeFormat(LOCALE, {
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  year: 'numeric',
})
const formatoDiaSemana = new Intl.DateTimeFormat(LOCALE, { weekday: 'long' })
// El 1 de enero de 2024 fue lunes.
const DIAS_SEMANA = Array.from({ length: 7 }, (_, indice) =>
  formatoDiaSemana.format(new Date(2024, 0, 1 + indice)),
)

function claveDe(fecha: Date): string {
  return `${fecha.getFullYear()}-${dosCifras(fecha.getMonth() + 1)}-${dosCifras(fecha.getDate())}`
}

const hoy = new Date()
const claveHoy = claveDe(hoy)
const primeroDelMes = ref(new Date(hoy.getFullYear(), hoy.getMonth(), 1))

const tituloMes = computed(() => formatoMes.format(primeroDelMes.value))

function cambiarMes(desplazamiento: number): void {
  const actual = primeroDelMes.value
  primeroDelMes.value = new Date(actual.getFullYear(), actual.getMonth() + desplazamiento, 1)
}

function irAHoy(): void {
  primeroDelMes.value = new Date(hoy.getFullYear(), hoy.getMonth(), 1)
}

// --- Ocultar completadas (se recuerda entre visitas) ---
const CLAVE_OCULTAR = 'gestor-tareas:ocultar-completadas-calendario'
function leerOcultar(): boolean {
  try {
    return localStorage.getItem(CLAVE_OCULTAR) === 'true'
  } catch {
    return false
  }
}
const ocultarCompletadas = ref(leerOcultar())
watch(ocultarCompletadas, (valor) => {
  try {
    localStorage.setItem(CLAVE_OCULTAR, String(valor))
  } catch {
    // Sin almacenamiento, la preferencia dura lo que la página.
  }
})

// Una entrada del calendario: una tarea o una de sus subtareas (`subtarea` no
// nulo), en el día de su propio vencimiento.
interface Entrada {
  clave: string
  fecha: string
  tarea: Tarea
  subtarea: Subtarea | null
}

// Entradas por día (`YYYY-MM-DD`), cada día por hora de vencimiento. De las
// subtareas solo van las pendientes (sin resolver) con vencimiento.
const entradasPorDia = computed(() => {
  const mapa = new Map<string, Entrada[]>()
  function anadir(entrada: Entrada): void {
    const dia = entrada.fecha.slice(0, 10)
    mapa.set(dia, [...(mapa.get(dia) ?? []), entrada])
  }
  for (const tarea of props.tareas) {
    if (ocultarCompletadas.value && tarea.completada) continue
    if (tarea.fecha_vencimiento) {
      anadir({ clave: `t${tarea.id}`, fecha: tarea.fecha_vencimiento, tarea, subtarea: null })
    }
    for (const subtarea of tarea.subtareas) {
      if (subtarea.resuelta || !subtarea.fecha_vencimiento) continue
      anadir({ clave: `s${subtarea.id}`, fecha: subtarea.fecha_vencimiento, tarea, subtarea })
    }
  }
  for (const lista of mapa.values()) lista.sort((a, b) => a.fecha.localeCompare(b.fecha))
  return mapa
})

const sinFecha = computed(() => props.tareas.filter((t) => !t.fecha_vencimiento).length)
const textoSinFecha = computed(() =>
  sinFecha.value === 1
    ? '1 tarea sin fecha de vencimiento'
    : `${sinFecha.value} tareas sin fecha de vencimiento`,
)

interface Dia {
  clave: string
  numero: number
  nombre: string
  esHoy: boolean
  entradas: Entrada[]
}

const diasDelMes = computed<Dia[]>(() => {
  const primero = primeroDelMes.value
  const total = new Date(primero.getFullYear(), primero.getMonth() + 1, 0).getDate()
  return Array.from({ length: total }, (_, indice) => {
    const fecha = new Date(primero.getFullYear(), primero.getMonth(), indice + 1)
    const clave = claveDe(fecha)
    return {
      clave,
      numero: indice + 1,
      nombre: formatoDia.format(fecha),
      esHoy: clave === claveHoy,
      entradas: entradasPorDia.value.get(clave) ?? [],
    }
  })
})

// Semanas de lunes a domingo; los huecos de otros meses quedan a `null`.
const semanas = computed<(Dia | null)[][]>(() => {
  const huecosIniciales = (primeroDelMes.value.getDay() + 6) % 7
  const celdas: (Dia | null)[] = [...Array<null>(huecosIniciales).fill(null), ...diasDelMes.value]
  while (celdas.length % 7 !== 0) celdas.push(null)
  return Array.from({ length: celdas.length / 7 }, (_, indice) =>
    celdas.slice(indice * 7, indice * 7 + 7),
  )
})

const diasConTareas = computed(() => diasDelMes.value.filter((dia) => dia.entradas.length > 0))

const raiz = useTemplateRef<HTMLElement>('raiz')
// Sin medida (ancho 0, p. ej. en jsdom) se usa la cuadrícula.
const { width: ancho } = useElementSize(raiz, undefined, { box: 'border-box' })
const enAgenda = computed(() => ancho.value > 0 && ancho.value < ANCHO_MINIMO_CUADRICULA)

// --- Días desplegados ("+N más") ---
const desplegados = ref<string[]>([])

function visibles(dia: Dia): Entrada[] {
  return desplegados.value.includes(dia.clave)
    ? dia.entradas
    : dia.entradas.slice(0, MAXIMO_VISIBLES)
}

function ocultas(dia: Dia): number {
  return dia.entradas.length - visibles(dia).length
}

// El botón "+N más" desaparece al desplegar: el foco va a la primera tarea
// que estaba oculta (tarea o subtarea).
async function desplegar(dia: Dia): Promise<void> {
  desplegados.value = [...desplegados.value, dia.clave]
  await nextTick()
  document
    .getElementById(`dia-${dia.clave}`)
    ?.querySelectorAll<HTMLButtonElement>('[data-entrada-calendario]')
    [MAXIMO_VISIBLES]?.focus()
}

// --- Arrastrar una tarea o subtarea a otro día ---
// Cambia solo el día de su vencimiento; la hora se conserva. Se suelta sobre la
// celda del día en la cuadrícula. Si la API falla, se queda en su día y el error
// queda en la tienda (la vista lo muestra).
const tiendaTareas = useTiendaTareas()
const arrastrada = ref<Entrada | null>(null)
const claveDestino = ref<string | null>(null)

function alEmpezarArrastre(evento: DragEvent, entrada: Entrada): void {
  arrastrada.value = entrada
  if (evento.dataTransfer) {
    evento.dataTransfer.effectAllowed = 'move'
    evento.dataTransfer.setData('text/plain', entrada.clave)
  }
}

function estaArrastrada(clave: string): boolean {
  return arrastrada.value?.clave === clave
}

function alTerminarArrastre(): void {
  arrastrada.value = null
  claveDestino.value = null
}

function alPasarPorDia(evento: DragEvent, dia: Dia): void {
  if (arrastrada.value === null) return
  evento.preventDefault()
  if (evento.dataTransfer) evento.dataTransfer.dropEffect = 'move'
  claveDestino.value = dia.clave
}

function alSalirDeDia(dia: Dia): void {
  if (claveDestino.value === dia.clave) claveDestino.value = null
}

async function alSoltarEnDia(evento: DragEvent, dia: Dia): Promise<void> {
  evento.preventDefault()
  const entrada = arrastrada.value
  alTerminarArrastre()
  if (!entrada || entrada.fecha.slice(0, 10) === dia.clave) return
  const fecha = `${dia.clave}${entrada.fecha.slice(10)}`
  const { tarea, subtarea } = entrada
  if (subtarea === null) {
    await tiendaTareas.cambiarVencimiento(tarea.id, fecha)
    return
  }
  // La edición de subtareas reemplaza todos sus campos: se envían los actuales.
  await tiendaTareas.editarSubtarea(tarea.id, subtarea.id, {
    nombre: subtarea.nombre,
    asignado: subtarea.asignado,
    prioridad: subtarea.prioridad,
    fecha_vencimiento: fecha,
  })
}

// Las semanas sin ninguna tarea se encogen: dejan sitio a las que tienen.
function semanaVacia(semana: (Dia | null)[]): boolean {
  return semana.every((dia) => dia === null || dia.entradas.length === 0)
}

function hora(fecha: string): string {
  return fecha.slice(11, 16)
}

const plantillaTareasDia = createReusableTemplate<{ dia: Dia }>()

// Tarjeta de cada tarea: como en el tablero, la tarea en foco lleva borde y
// relleno violeta, y debajo del nombre van sus iconos (subtareas, comentarios,
// foco, siguientes, hibernar y relacionadas).
const tiendaFoco = useTiendaFoco()
const CLASES_FOCO =
  'border-violet-500 bg-violet-50 ring-2 ring-violet-500 dark:border-violet-400 dark:bg-violet-950 dark:ring-violet-400'

function clasesTarjeta(tarea: Tarea): string[] {
  if (tiendaFoco.esTareaEnFoco(tarea.id)) return [CLASES_FOCO]
  return [
    BORDE_PRIORIDAD[clavePrioridad(tarea.prioridad)],
    tarea.completada ? 'text-muted-foreground' : 'bg-background',
  ]
}

// Botones de icono más pequeños que en el tablero, para que quepan en la celda.
const CLASE_ICONOS =
  'text-muted-foreground flex flex-wrap items-center gap-0.5 [&_button]:size-6 [&_button]:min-w-6 [&_svg]:size-3.5'
const CLASE_CONTADOR =
  'hover:bg-accent focus-visible:ring-ring/50 inline-flex h-6 items-center gap-0.5 rounded-sm px-1 text-xs tabular-nums outline-none focus-visible:ring-[3px]'
</script>

<template>
  <plantillaTareasDia.define v-slot="{ dia }">
    <ul
      v-if="dia.entradas.length > 0"
      :aria-label="`Tareas del ${dia.nombre}`"
      class="flex min-w-0 flex-col gap-1"
    >
      <template v-for="entrada in visibles(dia)" :key="entrada.clave">
        <li v-if="entrada.subtarea" class="flex min-w-0 flex-col">
          <div
            data-subtarea-calendario
            draggable="true"
            title="Arrastra a otro día para cambiar su vencimiento"
            :data-arrastrada="estaArrastrada(entrada.clave) || undefined"
            :class="[
              'min-w-0 cursor-grab rounded-sm border border-dashed border-sky-400 bg-sky-50 px-1.5 py-0.5 dark:border-sky-500 dark:bg-sky-950',
              estaArrastrada(entrada.clave) && 'opacity-50',
            ]"
            @dragstart="alEmpezarArrastre($event, entrada)"
            @dragend="alTerminarArrastre"
          >
            <button
              type="button"
              data-entrada-calendario
              class="hover:bg-accent focus-visible:ring-ring/50 block w-full min-w-0 rounded-sm text-left text-xs outline-none focus-visible:ring-[3px]"
              @click="emit('verSubtarea', entrada.tarea.id, entrada.subtarea.id)"
            >
              <span class="line-clamp-2 [overflow-wrap:anywhere]"
                ><span class="font-medium tabular-nums">{{ hora(entrada.fecha) }}</span
                >{{ ` ${entrada.subtarea.nombre}` }}</span
              >
            </button>
            <p class="text-muted-foreground flex min-w-0 items-center gap-1 text-[11px]">
              <ListTree aria-hidden="true" class="size-3 shrink-0" />
              <span class="truncate">Subtarea de: {{ entrada.tarea.nombre }}</span>
            </p>
          </div>
          <AvisoVencimiento
            class="mt-0.5"
            :vencimiento="entrada.fecha"
            :completada="entrada.subtarea.resuelta"
            :congelada-en="instanteCongelado(entrada.tarea)"
          />
        </li>
        <li v-else class="flex min-w-0 items-start gap-1">
          <div
            data-tarjeta-calendario
            draggable="true"
            title="Arrastra a otro día para cambiar su vencimiento"
            :data-arrastrada="estaArrastrada(entrada.clave) || undefined"
            :data-en-foco="tiendaFoco.esTareaEnFoco(entrada.tarea.id) ? 'true' : undefined"
            @dragstart="alEmpezarArrastre($event, entrada)"
            @dragend="alTerminarArrastre"
            :class="[
              'min-w-0 flex-1 cursor-grab rounded-sm border border-l-4 px-1.5 py-0.5',
              estaArrastrada(entrada.clave) && 'opacity-50',
              ...clasesTarjeta(entrada.tarea),
            ]"
          >
            <button
              type="button"
              data-tarea-calendario
              data-entrada-calendario
              :class="[
                'hover:bg-accent focus-visible:ring-ring/50 block w-full min-w-0 rounded-sm text-left text-xs outline-none focus-visible:ring-[3px]',
                entrada.tarea.completada && 'line-through',
              ]"
              @click="emit('verDetalle', entrada.tarea.id)"
            >
              <span class="line-clamp-2 [overflow-wrap:anywhere]"
                ><span class="font-medium tabular-nums">{{ hora(entrada.fecha) }}</span
                >{{ ` ${entrada.tarea.nombre}` }}</span
              >
            </button>
            <div data-iconos-calendario :class="CLASE_ICONOS">
              <button
                v-if="entrada.tarea.subtareas.length > 0"
                type="button"
                :class="CLASE_CONTADOR"
                :aria-label="`${entrada.tarea.subtareas.length} subtareas de ${entrada.tarea.nombre}`"
                :title="`${entrada.tarea.subtareas.length} subtareas de ${entrada.tarea.nombre}`"
                @click="emit('verDetalle', entrada.tarea.id)"
              >
                {{ entrada.tarea.subtareas.length }}<ListTree aria-hidden="true" />
              </button>
              <button
                type="button"
                :class="CLASE_CONTADOR"
                :aria-label="`Comentarios de ${entrada.tarea.nombre}`"
                :title="`Comentarios de ${entrada.tarea.nombre}`"
                @click="emit('verDetalle', entrada.tarea.id)"
              >
                <MessageSquare aria-hidden="true" />
              </button>
              <BotonFoco :tarea-id="entrada.tarea.id" :nombre="entrada.tarea.nombre" compacto />
              <BotonSiguientes
                :tarea-id="entrada.tarea.id"
                :nombre="entrada.tarea.nombre"
                :completada="entrada.tarea.completada"
                compacto
              />
              <BotonHibernar :tarea="entrada.tarea" compacto />
              <button
                v-if="entrada.tarea.vinculadas.length > 0"
                type="button"
                :class="CLASE_CONTADOR"
                :aria-label="`${entrada.tarea.vinculadas.length} tareas relacionadas de ${entrada.tarea.nombre}`"
                :title="`${entrada.tarea.vinculadas.length} tareas relacionadas de ${entrada.tarea.nombre}`"
                @click="emit('verDetalle', entrada.tarea.id)"
              >
                {{ entrada.tarea.vinculadas.length }}<Link2 aria-hidden="true" />
              </button>
            </div>
          </div>
          <AvisoVencimiento
            class="mt-0.5"
            :vencimiento="entrada.tarea.fecha_vencimiento"
            :completada="entrada.tarea.completada"
            :congelada-en="instanteCongelado(entrada.tarea)"
          />
        </li>
      </template>
    </ul>
    <Button
      v-if="ocultas(dia) > 0"
      type="button"
      variant="link"
      size="sm"
      class="h-6 self-start px-1 text-xs"
      :aria-label="`+${ocultas(dia)} más (${dia.nombre})`"
      @click="desplegar(dia)"
      >+{{ ocultas(dia) }} más</Button
    >
  </plantillaTareasDia.define>

  <div
    ref="raiz"
    data-testid="calendario-tareas"
    class="bg-card text-card-foreground mt-4 flex min-w-0 flex-col gap-3 rounded-xl border p-4 shadow-xs"
  >
    <div class="flex flex-wrap items-center gap-2">
      <h3
        id="titulo-calendario"
        data-titulo-mes
        class="mr-auto text-base font-semibold first-letter:uppercase"
        aria-live="polite"
      >
        {{ tituloMes }}
      </h3>
      <div class="flex shrink-0 items-center gap-2">
        <!-- En la agenda (estrecha) solo flechas, para que quepan en una línea. -->
        <Button
          type="button"
          variant="outline"
          :size="enAgenda ? 'icon' : 'sm'"
          :class="enAgenda ? 'size-8' : undefined"
          :aria-label="enAgenda ? 'Mes anterior' : undefined"
          :title="enAgenda ? 'Mes anterior' : undefined"
          @click="cambiarMes(-1)"
        >
          <ChevronLeft aria-hidden="true" />
          <template v-if="!enAgenda">Mes anterior</template>
        </Button>
        <Button type="button" variant="outline" size="sm" @click="irAHoy">Hoy</Button>
        <Button
          type="button"
          variant="outline"
          :size="enAgenda ? 'icon' : 'sm'"
          :class="enAgenda ? 'size-8' : undefined"
          :aria-label="enAgenda ? 'Mes siguiente' : undefined"
          :title="enAgenda ? 'Mes siguiente' : undefined"
          @click="cambiarMes(1)"
        >
          <template v-if="!enAgenda">Mes siguiente</template>
          <ChevronRight aria-hidden="true" />
        </Button>
      </div>
    </div>

    <div class="flex flex-wrap items-center justify-between gap-2">
      <p v-if="sinFecha > 0" class="text-muted-foreground text-sm">
        <NombreRelacionado tipo="sinVencimiento" :nombre="textoSinFecha" class="underline" />
      </p>
      <!-- Su texto visible es su nombre accesible (WCAG 2.5.3). -->
      <Button
        type="button"
        size="sm"
        class="ml-auto"
        :variant="ocultarCompletadas ? 'default' : 'outline'"
        :aria-pressed="ocultarCompletadas"
        @click="ocultarCompletadas = !ocultarCompletadas"
      >
        <EyeOff aria-hidden="true" />
        Ocultar completadas
      </Button>
    </div>

    <template v-if="enAgenda">
      <p v-if="diasConTareas.length === 0" class="text-muted-foreground text-sm">
        No hay tareas que venzan este mes.
      </p>
      <ol v-else data-agenda :aria-label="`Agenda de ${tituloMes}`" class="flex flex-col gap-3">
        <li v-for="dia in diasConTareas" :key="dia.clave">
          <section
            :id="`dia-${dia.clave}`"
            :aria-label="dia.nombre"
            :aria-current="dia.esHoy ? 'date' : undefined"
            :class="[
              'flex flex-col gap-2 rounded-md border p-2',
              dia.esHoy && 'border-primary bg-primary/5',
            ]"
          >
            <h3 class="text-sm font-semibold">{{ dia.nombre }}</h3>
            <plantillaTareasDia.reuse :dia="dia" />
          </section>
        </li>
      </ol>
    </template>

    <table v-else class="w-full table-fixed border-collapse" aria-labelledby="titulo-calendario">
      <thead>
        <tr>
          <th
            v-for="nombre in DIAS_SEMANA"
            :key="nombre"
            scope="col"
            class="text-muted-foreground truncate px-1 py-1 text-left text-xs font-medium"
          >
            {{ nombre }}
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(semana, indiceSemana) in semanas" :key="indiceSemana">
          <td
            v-for="(dia, indiceDia) in semana"
            :key="dia?.clave ?? `hueco-${indiceSemana}-${indiceDia}`"
            :class="[
              semanaVacia(semana) ? 'h-14 border p-1 align-top' : 'h-28 border p-1 align-top',
              dia === null && 'bg-muted/30',
              dia?.esHoy && 'bg-primary/5',
              dia &&
                claveDestino === dia.clave &&
                'bg-primary/10 outline-primary outline-2 -outline-offset-2',
            ]"
            :data-destino-arrastre="dia && claveDestino === dia.clave ? 'true' : undefined"
            @dragover="dia && alPasarPorDia($event, dia)"
            @dragleave="dia && alSalirDeDia(dia)"
            @drop="dia && alSoltarEnDia($event, dia)"
          >
            <div
              v-if="dia"
              :id="`dia-${dia.clave}`"
              role="group"
              :aria-label="dia.nombre"
              :aria-current="dia.esHoy ? 'date' : undefined"
              class="flex min-w-0 flex-col gap-1"
            >
              <span
                aria-hidden="true"
                :class="[
                  'inline-flex size-6 items-center justify-center self-start rounded-full text-xs tabular-nums',
                  dia.esHoy ? 'bg-primary text-primary-foreground font-semibold' : '',
                ]"
                >{{ dia.numero }}</span
              >
              <plantillaTareasDia.reuse :dia="dia" />
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
