<script setup lang="ts">
import { Camera, ChevronLeft, Palette, Plus, ZoomIn, ZoomOut } from '@lucide/vue'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, RouterLink, useRouter } from 'vue-router'

import { guardarContenidoDiagrama, obtenerDiagrama } from '@/api/gantt'
import type { ColoresGantt, ContenidoGantt, DiagramaGanttDetalle } from '@/api/tipos'
import DialogoDescartarCambios from '@/componentes/compartido/DialogoDescartarCambios.vue'
import { CLASE_SUPERFICIE, CLASE_TARJETA, CLASE_VACIO } from '@/componentes/cpos/estilos'
import LienzoGantt from '@/componentes/gantt/LienzoGantt.vue'
import OpcionesVistaGantt from '@/componentes/gantt/OpcionesVistaGantt.vue'
import { Button } from '@/componentes/ui/button'
import { useConfirmarDescarte } from '@/composables/useConfirmarDescarte'
import { useModoOscuro } from '@/composables/useModoOscuro'
import { COLORES_GANTT_POR_DEFECTO, firmaContenido, validarContenido } from '@/lib/gantt'
import { hacerSnapshot, nombreArchivoSnapshot } from '@/lib/snapshot'

// Editor de un diagrama de Gantt: cabecera con el nombre y la descripción, y el
// diagrama de SVAR en una tarjeta que ocupa el alto disponible. Los cambios se
// guardan con «Guardar» (reemplaza todo el contenido); mientras no se guarden
// se marca «Cambios sin guardar» y salir pide confirmar el descarte. «Colores»
// despliega un selector por tipo de barra; el diagrama se repinta al momento y
// los colores se guardan con el resto.

const TIPOS_COLOR: { clave: keyof ColoresGantt; etiqueta: string; accesible: string }[] = [
  { clave: 'tarea', etiqueta: 'Tareas', accesible: 'Color de las tareas' },
  { clave: 'subtarea', etiqueta: 'Subtareas', accesible: 'Color de las subtareas' },
  { clave: 'resumen', etiqueta: 'Tareas resumen', accesible: 'Color de las tareas resumen' },
  { clave: 'hito', etiqueta: 'Hitos', accesible: 'Color de los hitos' },
]
const props = defineProps<{ id: string }>()

const router = useRouter()
const { temaActual } = useModoOscuro()
const oscuro = computed(() => temaActual.value === 'oscuro')

const diagrama = ref<DiagramaGanttDetalle | null>(null)
const cargando = ref(true)
const errorCarga = ref<string | null>(null)

// El lienzo se vuelve a montar (otra `key`) al cargar lo guardado, con los ids
// nuevos que devuelve la API.
const version = ref(0)
const lienzo = ref<InstanceType<typeof LienzoGantt> | null>(null)

// Cambios: se comparan las huellas del contenido cargado y del actual.
const firmaBase = ref<string | null>(null)
const firmaActual = ref<string | null>(null)
const numTareas = ref(0)
const colores = ref<ColoresGantt>({ ...COLORES_GANTT_POR_DEFECTO })
const coloresBase = ref<ColoresGantt>({ ...COLORES_GANTT_POR_DEFECTO })
const panelColores = ref(false)

// «Ver»: qué se dibuja en el diagrama. El % de avance de cada tarea y la línea
// de hoy son preferencias de este navegador (para todos los diagramas); la
// fecha de la línea (vacía: hoy) es de cada diagrama. Nada de esto es parte del
// diagrama: no cuenta como cambio sin guardar.
const CLAVE_MOSTRAR_AVANCE = 'gestor-tareas:gantt-mostrar-avance'
const CLAVE_MOSTRAR_HOY = 'gestor-tareas:gantt-mostrar-hoy'
const claveFechaHoy = (id: string) => `gestor-tareas:gantt-fecha-hoy:${id}`

function leer(clave: string): string | null {
  try {
    return localStorage.getItem(clave)
  } catch {
    return null
  }
}

function recordar(clave: string, valor: string): void {
  try {
    if (valor === '') localStorage.removeItem(clave)
    else localStorage.setItem(clave, valor)
  } catch {
    // Sin almacenamiento, la preferencia vale solo mientras siga abierta la vista.
  }
}

const mostrarAvance = ref(leer(CLAVE_MOSTRAR_AVANCE) === 'true')
const mostrarHoy = ref(leer(CLAVE_MOSTRAR_HOY) !== 'false')
const fechaHoy = ref(leer(claveFechaHoy(props.id)) ?? '')

watch(mostrarAvance, (valor) => recordar(CLAVE_MOSTRAR_AVANCE, String(valor)))
watch(mostrarHoy, (valor) => recordar(CLAVE_MOSTRAR_HOY, String(valor)))
watch(fechaHoy, (valor) => recordar(claveFechaHoy(props.id), valor))
watch(
  () => props.id,
  (id) => {
    fechaHoy.value = leer(claveFechaHoy(id)) ?? ''
  },
)
const coloresCambiados = computed(() =>
  TIPOS_COLOR.some(({ clave }) => colores.value[clave] !== coloresBase.value[clave]),
)
const sucio = computed(
  () =>
    firmaBase.value !== null && (firmaActual.value !== firmaBase.value || coloresCambiados.value),
)

const guardando = ref(false)
const errorGuardado = ref<string | null>(null)

// «Snapshot»: un PNG de la pantalla tal como se ve (nombre, descripción y el
// diagrama), sin los controles de la cabecera ni el panel de colores, que van
// marcados con `data-sin-snapshot`. Se descarga y, si se puede, se copia al
// portapapeles.
const zonaSnapshot = ref<HTMLElement | null>(null)
const haciendoSnapshot = ref(false)
const avisoSnapshot = ref<string | null>(null)
const errorSnapshot = ref<string | null>(null)

// Mientras se captura, el diagrama muestra el proyecto entero (zoom ajustado
// por el lienzo) y el % de avance de cada tarea aunque esté desactivado; al
// terminar (también si falla) todo vuelve a como estaba.
const avanceEnCaptura = ref(false)

async function snapshot(): Promise<void> {
  if (!zonaSnapshot.value || !diagrama.value || haciendoSnapshot.value) return
  haciendoSnapshot.value = true
  avisoSnapshot.value = null
  errorSnapshot.value = null
  avanceEnCaptura.value = true
  let restaurar: (() => Promise<void>) | undefined
  try {
    await nextTick()
    restaurar = await lienzo.value?.ajustarParaCaptura()
    const { copiada } = await hacerSnapshot(
      zonaSnapshot.value,
      nombreArchivoSnapshot(diagrama.value.nombre, new Date()),
    )
    avisoSnapshot.value = copiada
      ? 'Captura descargada y copiada al portapapeles.'
      : 'Captura descargada.'
  } catch (motivo) {
    errorSnapshot.value = (motivo as Error).message
  } finally {
    await restaurar?.()
    avanceEnCaptura.value = false
    haciendoSnapshot.value = false
  }
}
const guardadoCorrecto = ref(false)

async function cargar(): Promise<void> {
  cargando.value = true
  errorCarga.value = null
  diagrama.value = null
  firmaBase.value = null
  firmaActual.value = null
  try {
    mostrar(await obtenerDiagrama(Number(props.id)))
  } catch (motivo) {
    errorCarga.value = (motivo as Error).message
  } finally {
    cargando.value = false
  }
}

function mostrar(datos: DiagramaGanttDetalle): void {
  diagrama.value = datos
  colores.value = { ...datos.colores }
  coloresBase.value = { ...datos.colores }
  numTareas.value = datos.tareas.length
  version.value += 1
}

function alCargarLienzo(contenido: ContenidoGantt): void {
  firmaBase.value = firmaContenido(contenido)
  alCambiar(contenido)
}

function cambiarColor(clave: keyof ColoresGantt, evento: Event): void {
  colores.value = { ...colores.value, [clave]: (evento.target as HTMLInputElement).value }
  guardadoCorrecto.value = false
}

function restablecerColores(): void {
  colores.value = { ...COLORES_GANTT_POR_DEFECTO }
  guardadoCorrecto.value = false
}

function alCambiar(contenido: ContenidoGantt): void {
  firmaActual.value = firmaContenido(contenido)
  numTareas.value = contenido.tareas.length
  if (sucio.value) guardadoCorrecto.value = false
}

async function guardar(): Promise<void> {
  const actual = diagrama.value
  if (!actual || !lienzo.value || guardando.value) return
  const contenido = lienzo.value.contenido()
  errorGuardado.value = validarContenido(contenido)
  if (errorGuardado.value) return
  guardando.value = true
  try {
    const guardado = await guardarContenidoDiagrama(actual.id, {
      ...contenido,
      colores: { ...colores.value },
    })
    firmaBase.value = null
    mostrar(guardado)
    guardadoCorrecto.value = true
  } catch (motivo) {
    errorGuardado.value = (motivo as Error).message
  } finally {
    guardando.value = false
  }
}

onMounted(cargar)
watch(
  () => props.id,
  () => void cargar(),
)

// --- Salir con cambios sin guardar ----------------------------------------------
const descarte = useConfirmarDescarte(() => sucio.value)
const confirmandoDescarte = descarte.confirmando
let saliendo = false

function confirmarSalida(destino: string): boolean {
  if (saliendo || !sucio.value) return true
  descarte.pedirCierre(() => {
    saliendo = true
    void router.push(destino).finally(() => {
      saliendo = false
    })
  })
  return false
}

onBeforeRouteLeave((destino) => confirmarSalida(destino.fullPath))
onBeforeRouteUpdate((destino) => confirmarSalida(destino.fullPath))

// Cerrar o recargar la pestaña: el aviso del navegador.
function alDescargarPagina(evento: BeforeUnloadEvent): void {
  if (!sucio.value) return
  evento.preventDefault()
}

onMounted(() => window.addEventListener('beforeunload', alDescargarPagina))
onBeforeUnmount(() => window.removeEventListener('beforeunload', alDescargarPagina))
</script>

<template>
  <section ref="zonaSnapshot" class="flex h-[calc(100dvh-7.5rem)] min-h-[32rem] min-w-0 flex-col">
    <RouterLink
      to="/gantt"
      class="text-muted-foreground hover:text-foreground inline-flex w-fit items-center gap-1 text-sm"
      ><ChevronLeft class="size-4" aria-hidden="true" />Gantt</RouterLink
    >

    <p v-if="errorCarga" class="text-destructive mt-4 text-sm" role="alert">{{ errorCarga }}</p>
    <p v-else-if="cargando" :class="`${CLASE_VACIO} mt-4`">Cargando diagrama…</p>

    <template v-else-if="diagrama">
      <div class="mt-1 flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <h2 class="text-xl font-semibold [overflow-wrap:anywhere]">{{ diagrama.nombre }}</h2>
          <p
            v-if="diagrama.descripcion"
            class="text-muted-foreground mt-1 text-sm [overflow-wrap:anywhere]"
          >
            {{ diagrama.descripcion }}
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-2" data-sin-snapshot>
          <span
            v-if="avisoSnapshot"
            data-testid="aviso-snapshot"
            role="status"
            class="text-sm text-emerald-700 dark:text-emerald-400"
            >{{ avisoSnapshot }}</span
          >
          <span v-if="errorSnapshot" role="alert" class="text-destructive text-sm">{{
            errorSnapshot
          }}</span>
          <span
            v-if="sucio"
            data-testid="cambios-sin-guardar"
            class="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-900 dark:bg-amber-900/40 dark:text-amber-100"
            >Cambios sin guardar</span
          >
          <span
            v-else-if="guardadoCorrecto"
            role="status"
            class="text-sm text-emerald-700 dark:text-emerald-400"
            >Cambios guardados.</span
          >
          <Button
            type="button"
            variant="outline"
            data-testid="boton-colores"
            aria-controls="panel-colores-gantt"
            :aria-expanded="panelColores"
            @click="panelColores = !panelColores"
          >
            <Palette aria-hidden="true" />Colores
          </Button>
          <OpcionesVistaGantt
            v-model:avance="mostrarAvance"
            v-model:hoy="mostrarHoy"
            v-model:fecha-hoy="fechaHoy"
          />
          <Button
            type="button"
            variant="outline"
            data-testid="boton-snapshot"
            title="Descargar una imagen PNG del diagrama, sin estos botones"
            :disabled="haciendoSnapshot"
            @click="snapshot"
          >
            <Camera aria-hidden="true" />Snapshot
          </Button>
          <div role="group" aria-label="Zoom" class="flex gap-1">
            <Button
              type="button"
              size="icon"
              variant="outline"
              aria-label="Alejar"
              title="Alejar"
              @click="lienzo?.alejar()"
            >
              <ZoomOut aria-hidden="true" />
            </Button>
            <Button
              type="button"
              size="icon"
              variant="outline"
              aria-label="Acercar"
              title="Acercar"
              @click="lienzo?.acercar()"
            >
              <ZoomIn aria-hidden="true" />
            </Button>
          </div>
          <Button
            type="button"
            variant="success"
            data-testid="guardar-gantt"
            :disabled="!sucio || guardando"
            @click="guardar"
            >{{ guardando ? 'Guardando…' : 'Guardar' }}</Button
          >
        </div>
      </div>

      <div
        v-if="panelColores"
        id="panel-colores-gantt"
        data-testid="panel-colores"
        data-sin-snapshot
        :class="`${CLASE_TARJETA} mt-3 flex flex-wrap items-end gap-x-6 gap-y-3`"
      >
        <div v-for="tipo in TIPOS_COLOR" :key="tipo.clave" class="flex items-center gap-2">
          <input
            :id="`color-gantt-${tipo.clave}`"
            type="color"
            class="border-input h-8 w-10 cursor-pointer rounded-md border bg-transparent p-0.5"
            :aria-label="tipo.accesible"
            :value="colores[tipo.clave]"
            @input="cambiarColor(tipo.clave, $event)"
          />
          <label :for="`color-gantt-${tipo.clave}`" class="text-sm font-medium">{{
            tipo.etiqueta
          }}</label>
        </div>
        <Button
          type="button"
          size="sm"
          variant="ghost"
          data-testid="restablecer-colores"
          class="ml-auto"
          @click="restablecerColores"
          >Restablecer colores</Button
        >
      </div>

      <p v-if="errorGuardado" class="text-destructive mt-2 text-sm" role="alert">
        {{ errorGuardado }}
      </p>

      <div :class="`${CLASE_SUPERFICIE} mt-4 flex min-h-0 flex-1 flex-col overflow-hidden`">
        <div
          v-if="numTareas === 0"
          class="bg-muted/50 flex flex-wrap items-center justify-between gap-2 border-b px-4 py-3"
        >
          <p :class="CLASE_VACIO">
            Este diagrama todavía no tiene tareas. Añade la primera y ve completándolo desde la
            barra de herramientas o el menú contextual.
          </p>
          <Button
            type="button"
            size="sm"
            variant="success"
            data-testid="primera-tarea"
            @click="lienzo?.anadirTarea()"
          >
            <Plus aria-hidden="true" />Añadir la primera tarea
          </Button>
        </div>
        <div class="min-h-0 flex-1">
          <LienzoGantt
            :key="version"
            ref="lienzo"
            :tareas="diagrama.tareas"
            :enlaces="diagrama.enlaces"
            :oscuro="oscuro"
            :colores="colores"
            :mostrar-avance="mostrarAvance || avanceEnCaptura"
            :mostrar-hoy="mostrarHoy"
            :fecha-hoy="fechaHoy"
            @listo="alCargarLienzo"
            @cambio="alCambiar"
          />
        </div>
      </div>
    </template>

    <DialogoDescartarCambios
      :abierto="confirmandoDescarte"
      @update:abierto="descarte.alCambiarConfirmacion"
      @descartar="descarte.descartar"
      @cierre-foco="descarte.alDevolverFoco"
    />
  </section>
</template>
