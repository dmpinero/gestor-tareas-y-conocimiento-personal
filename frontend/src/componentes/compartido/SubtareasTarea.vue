<script setup lang="ts">
import { Circle, CircleCheck, MessageSquare, Pencil, Plus, Trash } from '@lucide/vue'
import { createReusableTemplate, useElementSize } from '@vueuse/core'
import { computed, nextTick, onMounted, reactive, ref, useTemplateRef } from 'vue'

import type { DatosEdicionSubtarea, DatosSubtarea, Subtarea, Tarea } from '@/api/tipos'
import BotonFoco from '@/componentes/compartido/BotonFoco.vue'
import BotonSiguientes from '@/componentes/compartido/BotonSiguientes.vue'
import ComentariosTarea from '@/componentes/compartido/ComentariosTarea.vue'
import ContadorVencimiento from '@/componentes/compartido/ContadorVencimiento.vue'
import InsigniaFoco from '@/componentes/compartido/InsigniaFoco.vue'
import NombreRelacionado from '@/componentes/compartido/NombreRelacionado.vue'
import SelectorFechaHora from '@/componentes/compartido/SelectorFechaHora.vue'
import VencimientoCorto from '@/componentes/compartido/VencimientoCorto.vue'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/componentes/ui/table'
import {
  ERROR_NOMBRE_SUBTAREA_OBLIGATORIO,
  MAX_NOMBRE_SUBTAREA,
  validarNombreSubtarea,
} from '@/lib/subtareas'
import { registrarBorrador } from '@/composables/useConfirmarDescarte'
import { aFechaHoraIso, formatearFechaHora } from '@/lib/fechas'
import { estaHibernada, instanteCongelado } from '@/lib/hibernacion'
import { useTiendaFoco } from '@/stores/foco'
import { useTiendaSiguientes } from '@/stores/siguientes'
import { useTiendaTareas } from '@/stores/tareas'

// Subtareas de una tarea: listado, alta en línea, edición en línea (con
// confirmación), marcar como resuelta, eliminar (con confirmación) y un panel
// de comentarios por subtarea. Lee y escribe a través del almacén de tareas; la tarea actualizada
// llega de vuelta por `tarea` (el almacén la reemplaza con la respuesta). Los
// fallos de la API quedan en `tienda.error`, que muestra el detalle.
// `subtareaDestacadaId`: la subtarea por la que se abrió el detalle (p. ej. desde
// una entrada de subtarea en «A continuación»); se resalta y se desplaza a la vista.
const props = defineProps<{ tarea: Tarea; subtareaDestacadaId?: number | null }>()

const tienda = useTiendaTareas()
const tiendaFoco = useTiendaFoco()
const tiendaSiguientes = useTiendaSiguientes()

// Una subtarea es «Siguiente» si está en la cola de siguientes o es la
// destacada al abrir el detalle.
function esSiguiente(subtarea: Subtarea): boolean {
  return (
    subtarea.id === props.subtareaDestacadaId ||
    tiendaSiguientes.estaEnCola(props.tarea.id, subtarea.id)
  )
}

// La subtarea en foco lleva borde violeta e insignia "En foco"; una siguiente
// (si no está en foco), borde azul e insignia "Siguiente".
function claseFoco(subtarea: Subtarea): string {
  if (tiendaFoco.esSubtareaEnFoco(subtarea.id)) {
    return 'outline-2 -outline-offset-2 outline-violet-500 dark:outline-violet-400'
  }
  return esSiguiente(subtarea)
    ? 'outline-2 -outline-offset-2 outline-sky-500 bg-sky-50 dark:bg-sky-950/40 dark:outline-sky-400'
    : ''
}

onMounted(() => {
  if (props.subtareaDestacadaId == null) return
  void nextTick(() =>
    document
      .querySelector(`[data-subtarea-destacada="${props.subtareaDestacadaId}"]`)
      ?.scrollIntoView?.({ block: 'center' }),
  )
})

const MAX_PERSONA = 100
const VACIO = '—'
const ERROR_PERSONA_LARGA = `La persona asignada no puede superar ${MAX_PERSONA} caracteres.`
const ERROR_PRIORIDAD = 'La prioridad debe ser un número entero del 1 al 5.'
const ERROR_FECHA_VENCIMIENTO =
  'La fecha de vencimiento debe tener el formato dd/mm/aaaa hh:mm:ss y ser válida.'

const idBase = computed(() => `subtareas-tarea-${props.tarea.id}`)
const idPersonas = computed(() => `${idBase.value}-personas`)

// --- Tabla o tarjetas según el ancho disponible ---------------------------
// La tabla necesita unos 380 px con la columna de acciones (más si los nombres
// son largos); por debajo de 32rem (512 px) se desborda o queda justa, así que
// se pasa a una lista de tarjetas. Se mide el contenedor y no la ventana: en el
// detalle, la columna de comentarios estrecha el hueco aunque la ventana sea
// ancha. Se pinta una sola de las dos vistas (v-if) para no duplicar controles
// ni nombres accesibles. Sin medida (ancho 0, p. ej. en jsdom) se usa la tabla.
const ANCHO_MINIMO_TABLA = 512
const raiz = useTemplateRef<HTMLElement>('raiz')
const { width: ancho } = useElementSize(raiz, undefined, { box: 'border-box' })
const enTarjetas = computed(() => ancho.value > 0 && ancho.value < ANCHO_MINIMO_TABLA)

// Piezas compartidas por la tabla y las tarjetas, para no duplicar el marcado.
const plantillaAlternar = createReusableTemplate<{ subtarea: Subtarea }>()
const plantillaAcciones = createReusableTemplate<{ subtarea: Subtarea }>()
const plantillaEdicion = createReusableTemplate<{ subtarea: Subtarea }>()
const plantillaComentarios = createReusableTemplate<{ subtarea: Subtarea }>()
const plantillaVencimiento = createReusableTemplate<{ subtarea: Subtarea }>()

function claseResuelta(subtarea: Subtarea): string {
  return subtarea.resuelta ? 'text-muted-foreground line-through' : ''
}

const sinResolver = computed(
  () => props.tarea.subtareas.filter((subtarea) => !subtarea.resuelta).length,
)

// Avance: subtareas resueltas sobre el total, como texto ("1/3 resueltas") y
// como barra de progreso.
const resueltas = computed(() => props.tarea.subtareas.length - sinResolver.value)
const textoProgreso = computed(() => `${resueltas.value}/${props.tarea.subtareas.length} resueltas`)
const porcentajeResueltas = computed(() =>
  props.tarea.subtareas.length === 0
    ? 0
    : Math.round((resueltas.value / props.tarea.subtareas.length) * 100),
)

// --- Vencimiento ----------------------------------------------------------
// Como en las tareas: la cuenta atrás se para con la tarea hibernada o en DONE
// (`instanteCongelado`). Con la subtarea resuelta (o la tarea completada) ya no
// importa: basta la fecha con ✓, como en las tarjetas del tablero.
const congeladaEn = computed(() => instanteCongelado(props.tarea))
const hibernada = computed(() => estaHibernada(props.tarea))

function cerrada(subtarea: Subtarea): boolean {
  return props.tarea.completada || subtarea.resuelta
}

function textoOVacio(valor: string | number | null): string {
  return valor === null || valor === '' ? VACIO : String(valor)
}

async function alternar(subtarea: Subtarea): Promise<void> {
  await tienda.alternarSubtarea(props.tarea.id, subtarea.id)
}

// --- Comentarios de cada subtarea -----------------------------------------
// Se despliegan bajo la subtarea (una fila a todo lo ancho en la tabla, una
// sección dentro de la tarjeta), de una en una. El histórico se carga y guarda
// en su propio componente; cuando cambia el número de comentarios, el almacén
// ajusta el de la subtarea para que el botón lo refleje sin pedir la tarea.
const idComentariosAbiertos = ref<number | null>(null)

function idPanelComentarios(subtarea: Subtarea): string {
  return `${idBase.value}-comentarios-${subtarea.id}`
}

function alternarComentarios(subtarea: Subtarea): void {
  idComentariosAbiertos.value = idComentariosAbiertos.value === subtarea.id ? null : subtarea.id
}

function alActualizarComentarios(subtarea: Subtarea, total: number): void {
  tienda.fijarComentariosSubtarea(props.tarea.id, subtarea.id, total)
}

// --- Eliminar, con confirmación en la propia fila -------------------------
// Se confirma en línea y no con otra modal: el detalle ya es una modal y
// anidar otra complica el foco y el Escape.
const idConfirmando = ref<number | null>(null)

function idBotonEliminar(subtarea: Subtarea): string {
  return `${idBase.value}-eliminar-${subtarea.id}`
}

async function pedirConfirmacion(subtarea: Subtarea): Promise<void> {
  cerrarEdicion()
  idConfirmando.value = subtarea.id
  await nextTick()
  document.getElementById(`${idBase.value}-cancelar-eliminar`)?.focus()
}

async function cancelarEliminacion(subtarea: Subtarea): Promise<void> {
  idConfirmando.value = null
  await nextTick()
  document.getElementById(idBotonEliminar(subtarea))?.focus()
}

async function confirmarEliminacion(subtarea: Subtarea): Promise<void> {
  const eliminada = await tienda.eliminarSubtarea(props.tarea.id, subtarea.id)
  idConfirmando.value = null
  if (eliminada && idComentariosAbiertos.value === subtarea.id) idComentariosAbiertos.value = null
  await nextTick()
  // Si se borró, la fila ya no está: el foco pasa al botón de añadir (o al
  // primer campo si la fila de alta está abierta).
  const destino = eliminada
    ? (document.getElementById(`${idBase.value}-nombre`) ??
      document.getElementById(`${idBase.value}-anadir`))
    : document.getElementById(idBotonEliminar(subtarea))
  destino?.focus()
}

// --- Alta en línea --------------------------------------------------------
// Tras guardar, la fila se vacía y sigue abierta con el foco en Nombre para
// encadenar varias subtareas seguidas; Cancelar o Escape la cierran.
const anadiendo = ref(false)
const guardando = ref(false)
const errorAlta = ref<string | null>(null)
// La prioridad llega como número desde el `<input type="number">`, o como
// cadena vacía si se deja en blanco.
// La fecha de vencimiento es el texto del campo (`dd/mm/aaaa hh:mm:ss`).
interface FormularioSubtarea {
  nombre: string
  asignado: string
  prioridad: string | number | null
  fechaVencimiento: string
}
const formulario = reactive<FormularioSubtarea>({
  nombre: '',
  asignado: '',
  prioridad: '',
  fechaVencimiento: '',
})

function vaciarFormulario(): void {
  formulario.nombre = ''
  formulario.asignado = ''
  formulario.prioridad = ''
  formulario.fechaVencimiento = ''
  errorAlta.value = null
}

async function enfocarNombre(): Promise<void> {
  await nextTick()
  document.getElementById(`${idBase.value}-nombre`)?.focus()
}

async function abrirAlta(): Promise<void> {
  vaciarFormulario()
  anadiendo.value = true
  await enfocarNombre()
}

async function cancelarAlta(): Promise<void> {
  anadiendo.value = false
  vaciarFormulario()
  await nextTick()
  document.getElementById(`${idBase.value}-anadir`)?.focus()
}

// Mismas reglas para el alta y la edición.
function validar(campos: FormularioSubtarea): DatosSubtarea | { error: string } {
  const nombre = validarNombreSubtarea(campos.nombre)
  if ('error' in nombre) return nombre
  const datos: DatosSubtarea = { nombre: nombre.nombre }

  const asignado = campos.asignado.trim()
  if (asignado.length > MAX_PERSONA) return { error: ERROR_PERSONA_LARGA }
  if (asignado !== '') datos.asignado = asignado

  if (campos.prioridad !== null && campos.prioridad !== '') {
    const prioridad = Number(campos.prioridad)
    if (!Number.isInteger(prioridad) || prioridad < 1 || prioridad > 5) {
      return { error: ERROR_PRIORIDAD }
    }
    datos.prioridad = prioridad
  }

  if (campos.fechaVencimiento.trim() !== '') {
    const vencimiento = aFechaHoraIso(campos.fechaVencimiento)
    if (vencimiento === null) return { error: ERROR_FECHA_VENCIMIENTO }
    datos.fecha_vencimiento = vencimiento
  }
  return datos
}

async function guardar(): Promise<void> {
  if (guardando.value) return
  const resultado = validar(formulario)
  if ('error' in resultado) {
    errorAlta.value = resultado.error
    return
  }
  errorAlta.value = null
  guardando.value = true
  try {
    const creada = await tienda.crearSubtarea(props.tarea.id, resultado)
    // Si falla se conserva lo escrito; el mensaje queda en `tienda.error`.
    if (creada) {
      vaciarFormulario()
      await enfocarNombre()
    }
  } finally {
    guardando.value = false
  }
}

// --- Edición en línea, con confirmación ----------------------------------
// La fila se convierte en un formulario relleno. "Guardar" valida y pide
// confirmación en la propia fila; solo al confirmar se envía el reemplazo
// completo (persona, prioridad o fecha vacías se envían como `null` para
// vaciarlas).
// Cancelar o Escape en la confirmación vuelven al formulario; en el formulario
// cierran la edición y devuelven el foco al botón de editar.
const idEditando = ref<number | null>(null)
const confirmandoEdicion = ref(false)
const guardandoEdicion = ref(false)
const errorEdicion = ref<string | null>(null)
const edicion = reactive<FormularioSubtarea>({
  nombre: '',
  asignado: '',
  prioridad: '',
  fechaVencimiento: '',
})
let datosEdicion: DatosEdicionSubtarea | null = null

function idBotonEditar(idSubtarea: number): string {
  return `${idBase.value}-editar-${idSubtarea}`
}

function idCampoEdicion(
  subtarea: Subtarea,
  campo: 'nombre' | 'asignado' | 'prioridad' | 'vencimiento',
): string {
  return `${idBase.value}-edicion-${subtarea.id}-${campo}`
}

function cerrarEdicion(): void {
  idEditando.value = null
  confirmandoEdicion.value = false
  errorEdicion.value = null
  datosEdicion = null
}

async function enfocarNombreEdicion(subtarea: Subtarea): Promise<void> {
  await nextTick()
  document.getElementById(idCampoEdicion(subtarea, 'nombre'))?.focus()
}

async function abrirEdicion(subtarea: Subtarea): Promise<void> {
  idConfirmando.value = null
  cerrarEdicion()
  edicion.nombre = subtarea.nombre
  edicion.asignado = subtarea.asignado ?? ''
  edicion.prioridad = subtarea.prioridad ?? ''
  edicion.fechaVencimiento = subtarea.fecha_vencimiento
    ? formatearFechaHora(subtarea.fecha_vencimiento)
    : ''
  idEditando.value = subtarea.id
  await enfocarNombreEdicion(subtarea)
}

async function cancelarEdicion(subtarea: Subtarea): Promise<void> {
  cerrarEdicion()
  await nextTick()
  document.getElementById(idBotonEditar(subtarea.id))?.focus()
}

async function pedirConfirmacionEdicion(): Promise<void> {
  if (guardandoEdicion.value) return
  const resultado = validar(edicion)
  if ('error' in resultado) {
    errorEdicion.value = resultado.error
    return
  }
  errorEdicion.value = null
  datosEdicion = {
    nombre: resultado.nombre,
    asignado: resultado.asignado ?? null,
    prioridad: resultado.prioridad ?? null,
    fecha_vencimiento: resultado.fecha_vencimiento ?? null,
  }
  confirmandoEdicion.value = true
  await nextTick()
  document.getElementById(`${idBase.value}-cancelar-guardar`)?.focus()
}

async function volverAEdicion(subtarea: Subtarea): Promise<void> {
  confirmandoEdicion.value = false
  await enfocarNombreEdicion(subtarea)
}

async function confirmarEdicion(subtarea: Subtarea): Promise<void> {
  if (guardandoEdicion.value || !datosEdicion) return
  guardandoEdicion.value = true
  try {
    const editada = await tienda.editarSubtarea(props.tarea.id, subtarea.id, datosEdicion)
    if (editada) {
      await cancelarEdicion(subtarea)
    } else {
      // Se conserva lo escrito; el mensaje queda en `tienda.error`.
      await volverAEdicion(subtarea)
    }
  } finally {
    guardandoEdicion.value = false
  }
}

// --- Cambios sin guardar ---------------------------------------------------
// Si la modal que lo contiene se cierra, se perdería la subtarea a medio
// escribir o la edición cambiada: la modal pide confirmación.
function textoCampo(valor: string | number | null | undefined): string {
  return String(valor ?? '').trim()
}

registrarBorrador(() => {
  const altaEscrita =
    anadiendo.value &&
    [
      formulario.nombre,
      formulario.asignado,
      formulario.prioridad,
      formulario.fechaVencimiento,
    ].some((valor) => textoCampo(valor) !== '')
  if (altaEscrita) return true
  const original = props.tarea.subtareas.find((subtarea) => subtarea.id === idEditando.value)
  if (!original) return false
  return (
    textoCampo(edicion.nombre) !== textoCampo(original.nombre) ||
    textoCampo(edicion.asignado) !== textoCampo(original.asignado) ||
    textoCampo(edicion.prioridad) !== textoCampo(original.prioridad) ||
    textoCampo(edicion.fechaVencimiento) !==
      textoCampo(original.fecha_vencimiento ? formatearFechaHora(original.fecha_vencimiento) : '')
  )
})
</script>

<template>
  <section ref="raiz" class="@container" :aria-labelledby="`${idBase}-titulo`">
    <plantillaAlternar.define v-slot="{ subtarea }">
      <Button
        variant="ghost"
        size="icon"
        class="size-8 shrink-0"
        :aria-pressed="subtarea.resuelta ? 'true' : 'false'"
        :aria-label="`Marcar como resuelta la subtarea ${subtarea.nombre}`"
        @click="alternar(subtarea)"
      >
        <CircleCheck v-if="subtarea.resuelta" class="text-success" aria-hidden="true" />
        <Circle v-else aria-hidden="true" />
      </Button>
    </plantillaAlternar.define>

    <plantillaAcciones.define v-slot="{ subtarea }">
      <div
        v-if="idConfirmando === subtarea.id"
        role="group"
        :aria-label="`¿Eliminar la subtarea ${subtarea.nombre}?`"
        class="flex items-center justify-end gap-2"
        @keydown.esc.stop.prevent="cancelarEliminacion(subtarea)"
      >
        <Button variant="destructive" size="sm" @click="confirmarEliminacion(subtarea)"
          >Eliminar</Button
        >
        <Button
          :id="`${idBase}-cancelar-eliminar`"
          variant="outline"
          size="sm"
          @click="cancelarEliminacion(subtarea)"
          >Cancelar</Button
        >
      </div>
      <div v-else class="flex items-center justify-end gap-1">
        <BotonFoco
          :tarea-id="props.tarea.id"
          :subtarea-id="subtarea.id"
          :nombre="subtarea.nombre"
          compacto
        />
        <BotonSiguientes
          :tarea-id="props.tarea.id"
          :subtarea-id="subtarea.id"
          :nombre="subtarea.nombre"
          :completada="props.tarea.completada || subtarea.resuelta"
          compacto
        />
        <Button
          variant="ghost"
          size="sm"
          class="h-8 gap-1 px-2"
          :aria-expanded="idComentariosAbiertos === subtarea.id ? 'true' : 'false'"
          :aria-controls="idPanelComentarios(subtarea)"
          @click="alternarComentarios(subtarea)"
        >
          <MessageSquare aria-hidden="true" />
          <!-- El número visible forma parte del nombre accesible (WCAG 2.5.3). -->
          <span class="sr-only">{{
            subtarea.comentarios > 0
              ? `Comentarios de la subtarea ${subtarea.nombre}: `
              : `Comentarios de la subtarea ${subtarea.nombre}`
          }}</span>
          <span v-if="subtarea.comentarios > 0" data-testid="numero-comentarios-subtarea">{{
            subtarea.comentarios
          }}</span>
        </Button>
        <Button
          :id="idBotonEditar(subtarea.id)"
          variant="ghost"
          size="icon"
          class="size-8"
          :aria-label="`Editar subtarea ${subtarea.nombre}`"
          @click="abrirEdicion(subtarea)"
        >
          <Pencil aria-hidden="true" />
        </Button>
        <Button
          :id="idBotonEliminar(subtarea)"
          variant="ghost"
          size="icon"
          class="size-8"
          :aria-label="`Eliminar subtarea ${subtarea.nombre}`"
          @click="pedirConfirmacion(subtarea)"
        >
          <Trash aria-hidden="true" />
        </Button>
      </div>
    </plantillaAcciones.define>

    <!-- Las columnas dependen del ancho del contenedor (@lg = 32rem), no de la
         ventana: en un hueco estrecho los campos se apilan a todo lo ancho. -->
    <plantillaComentarios.define v-slot="{ subtarea }">
      <div :id="idPanelComentarios(subtarea)" data-testid="comentarios-subtarea">
        <ComentariosTarea
          :ruta="`/tareas/${props.tarea.id}/subtareas/${subtarea.id}/comentarios`"
          :contexto="`de la subtarea ${subtarea.nombre}`"
          @actualizados="(total) => alActualizarComentarios(subtarea, total)"
        />
      </div>
    </plantillaComentarios.define>

    <plantillaVencimiento.define v-slot="{ subtarea }">
      <span
        v-if="subtarea.fecha_vencimiento"
        data-testid="vencimiento-subtarea"
        class="inline-flex flex-wrap items-center gap-x-2"
      >
        <VencimientoCorto
          :vencimiento="subtarea.fecha_vencimiento"
          :completada="cerrada(subtarea)"
          :congelada-en="congeladaEn"
        />
        <ContadorVencimiento
          v-if="!cerrada(subtarea)"
          :vencimiento="subtarea.fecha_vencimiento"
          :congelada-en="congeladaEn"
          :hibernada="hibernada"
        />
      </span>
      <span v-else :class="claseResuelta(subtarea)">{{ VACIO }}</span>
    </plantillaVencimiento.define>

    <plantillaEdicion.define v-slot="{ subtarea }">
      <form
        class="grid gap-3 @lg:grid-cols-[1fr_12rem_7rem] @lg:items-end @3xl:grid-cols-[1fr_10rem_6rem_17rem]"
        :aria-label="`Editar subtarea ${subtarea.nombre}`"
        novalidate
        @submit.prevent="pedirConfirmacionEdicion"
        @keydown.esc.stop.prevent="cancelarEdicion(subtarea)"
      >
        <div class="flex min-w-0 flex-col gap-1.5">
          <Label :for="idCampoEdicion(subtarea, 'nombre')"
            >Nuevo nombre de la subtarea {{ subtarea.nombre }}</Label
          >
          <Input
            :id="idCampoEdicion(subtarea, 'nombre')"
            v-model="edicion.nombre"
            :maxlength="MAX_NOMBRE_SUBTAREA"
            required
            :readonly="confirmandoEdicion"
            :aria-invalid="errorEdicion === ERROR_NOMBRE_SUBTAREA_OBLIGATORIO ? 'true' : undefined"
            :aria-describedby="errorEdicion ? `${idBase}-error-edicion` : undefined"
          />
        </div>
        <div class="flex min-w-0 flex-col gap-1.5">
          <Label :for="idCampoEdicion(subtarea, 'asignado')"
            >Nueva persona asignada de la subtarea {{ subtarea.nombre }}</Label
          >
          <Input
            :id="idCampoEdicion(subtarea, 'asignado')"
            v-model="edicion.asignado"
            :maxlength="MAX_PERSONA"
            :list="idPersonas"
            autocomplete="off"
            :readonly="confirmandoEdicion"
          />
        </div>
        <div class="flex min-w-0 flex-col gap-1.5">
          <Label :for="idCampoEdicion(subtarea, 'prioridad')"
            >Nueva prioridad de la subtarea {{ subtarea.nombre }}</Label
          >
          <Input
            :id="idCampoEdicion(subtarea, 'prioridad')"
            v-model="edicion.prioridad"
            type="number"
            min="1"
            max="5"
            step="1"
            :readonly="confirmandoEdicion"
            :aria-invalid="errorEdicion === ERROR_PRIORIDAD ? 'true' : undefined"
          />
        </div>
        <div class="flex min-w-0 flex-col gap-1.5 @lg:col-span-3 @3xl:col-span-1">
          <Label :for="idCampoEdicion(subtarea, 'vencimiento')"
            >Nueva fecha de vencimiento de la subtarea {{ subtarea.nombre }}</Label
          >
          <SelectorFechaHora
            :id="idCampoEdicion(subtarea, 'vencimiento')"
            v-model="edicion.fechaVencimiento"
            :etiqueta="`Nueva fecha de vencimiento de la subtarea ${subtarea.nombre}`"
            anulable
            :readonly="confirmandoEdicion"
            :aria-invalid="errorEdicion === ERROR_FECHA_VENCIMIENTO ? 'true' : undefined"
          />
        </div>
        <div
          v-if="confirmandoEdicion"
          role="group"
          :aria-label="`¿Guardar los cambios de la subtarea ${subtarea.nombre}?`"
          class="flex flex-wrap items-center gap-2 @lg:col-span-3 @3xl:col-span-4"
          @keydown.esc.stop.prevent="volverAEdicion(subtarea)"
        >
          <span class="text-sm [overflow-wrap:anywhere]" aria-hidden="true"
            >¿Guardar los cambios de la subtarea {{ subtarea.nombre }}?</span
          >
          <Button
            type="button"
            size="sm"
            :disabled="guardandoEdicion"
            @click="confirmarEdicion(subtarea)"
            >Guardar</Button
          >
          <Button
            :id="`${idBase}-cancelar-guardar`"
            type="button"
            variant="outline"
            size="sm"
            @click="volverAEdicion(subtarea)"
            >Cancelar</Button
          >
        </div>
        <div v-else class="flex gap-2 @lg:col-span-3 @3xl:col-span-4">
          <Button type="submit" size="sm">Guardar</Button>
          <Button type="button" variant="outline" size="sm" @click="cancelarEdicion(subtarea)"
            >Cancelar</Button
          >
        </div>
        <p
          v-if="errorEdicion"
          :id="`${idBase}-error-edicion`"
          role="alert"
          class="text-destructive text-sm @lg:col-span-3 @3xl:col-span-4"
        >
          {{ errorEdicion }}
        </p>
      </form>
    </plantillaEdicion.define>

    <div class="mb-3 flex items-baseline gap-2">
      <h3 :id="`${idBase}-titulo`" class="text-base font-semibold">Subtareas</h3>
      <span data-testid="contador-subtareas" class="text-muted-foreground text-sm"
        >{{ sinResolver }} sin resolver</span
      >
    </div>

    <div
      v-if="props.tarea.subtareas.length > 0"
      data-testid="progreso-subtareas"
      class="mb-3 flex items-center gap-3"
    >
      <div
        role="progressbar"
        aria-label="Subtareas resueltas"
        aria-valuemin="0"
        :aria-valuemax="props.tarea.subtareas.length"
        :aria-valuenow="resueltas"
        :aria-valuetext="textoProgreso"
        class="bg-muted h-2 flex-1 overflow-hidden rounded-full"
      >
        <div
          class="bg-success h-full rounded-full transition-[width]"
          :style="{ width: `${porcentajeResueltas}%` }"
        />
      </div>
      <span class="text-muted-foreground text-sm whitespace-nowrap tabular-nums">{{
        textoProgreso
      }}</span>
    </div>

    <p v-if="props.tarea.subtareas.length === 0" class="text-muted-foreground text-sm">
      Esta tarea no tiene subtareas.
    </p>
    <ul v-else-if="enTarjetas" data-testid="tarjetas-subtareas" class="grid gap-2">
      <li
        v-for="subtarea in props.tarea.subtareas"
        :key="subtarea.id"
        data-testid="tarjeta-subtarea"
        :data-en-foco="tiendaFoco.esSubtareaEnFoco(subtarea.id) ? 'true' : undefined"
        :data-siguiente="esSiguiente(subtarea) ? 'true' : undefined"
        :data-subtarea-destacada="
          subtarea.id === props.subtareaDestacadaId ? subtarea.id : undefined
        "
        :class="['min-w-0 rounded-md border p-3', claseFoco(subtarea)]"
      >
        <plantillaEdicion.reuse v-if="idEditando === subtarea.id" :subtarea="subtarea" />
        <template v-else>
          <div class="flex items-center gap-2">
            <plantillaAlternar.reuse :subtarea="subtarea" />
            <span
              data-testid="nombre-subtarea"
              class="min-w-0 font-medium [overflow-wrap:anywhere]"
              :class="claseResuelta(subtarea)"
              >{{ subtarea.nombre }}</span
            >
            <InsigniaFoco v-if="tiendaFoco.esSubtareaEnFoco(subtarea.id)" />
            <span
              v-if="esSiguiente(subtarea)"
              data-insignia-siguiente
              class="inline-flex shrink-0 items-center rounded-full bg-sky-100 px-1.5 py-0.5 text-xs font-medium text-sky-800 dark:bg-sky-950 dark:text-sky-200"
              >Siguiente</span
            >
          </div>
          <dl class="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
            <dt class="text-muted-foreground">Persona asignada</dt>
            <dd class="min-w-0">
              <span class="[overflow-wrap:anywhere]" :class="claseResuelta(subtarea)"
                ><NombreRelacionado
                  v-if="subtarea.asignado"
                  tipo="persona"
                  :nombre="subtarea.asignado"
                /><template v-else>{{ textoOVacio(subtarea.asignado) }}</template></span
              >
            </dd>
            <dt class="text-muted-foreground">Prioridad</dt>
            <dd>
              <span :class="claseResuelta(subtarea)"
                ><NombreRelacionado
                  v-if="subtarea.prioridad !== null"
                  tipo="prioridad"
                  :nombre="String(subtarea.prioridad)"
                /><template v-else>{{ textoOVacio(subtarea.prioridad) }}</template></span
              >
            </dd>
            <dt class="text-muted-foreground">Vencimiento</dt>
            <dd class="min-w-0">
              <plantillaVencimiento.reuse :subtarea="subtarea" />
            </dd>
          </dl>
          <div class="mt-2">
            <plantillaAcciones.reuse :subtarea="subtarea" />
          </div>
        </template>
        <div v-if="idComentariosAbiertos === subtarea.id" class="mt-3 border-t pt-3">
          <plantillaComentarios.reuse :subtarea="subtarea" />
        </div>
      </li>
    </ul>
    <Table v-else data-testid="tabla-subtareas">
      <TableHeader>
        <TableRow>
          <TableHead>Nombre</TableHead>
          <TableHead>Persona asignada</TableHead>
          <TableHead>Prioridad</TableHead>
          <TableHead>Vencimiento</TableHead>
          <TableHead><span class="sr-only">Acciones</span></TableHead>
        </TableRow>
      </TableHeader>
      <TableBody class="[&_tr:nth-child(even)]:bg-muted/30">
        <template v-for="subtarea in props.tarea.subtareas" :key="subtarea.id">
          <TableRow
            :data-en-foco="tiendaFoco.esSubtareaEnFoco(subtarea.id) ? 'true' : undefined"
            :data-siguiente="esSiguiente(subtarea) ? 'true' : undefined"
            :data-subtarea-destacada="
              subtarea.id === props.subtareaDestacadaId ? subtarea.id : undefined
            "
            :class="claseFoco(subtarea)"
          >
            <TableCell v-if="idEditando === subtarea.id" colspan="5" class="whitespace-normal">
              <plantillaEdicion.reuse :subtarea="subtarea" />
            </TableCell>
            <template v-else>
              <TableCell class="whitespace-normal">
                <div class="flex items-center gap-2">
                  <plantillaAlternar.reuse :subtarea="subtarea" />
                  <span class="[overflow-wrap:anywhere]" :class="claseResuelta(subtarea)">{{
                    subtarea.nombre
                  }}</span>
                  <InsigniaFoco v-if="tiendaFoco.esSubtareaEnFoco(subtarea.id)" />
                  <span
                    v-if="esSiguiente(subtarea)"
                    data-insignia-siguiente
                    class="inline-flex shrink-0 items-center rounded-full bg-sky-100 px-1.5 py-0.5 text-xs font-medium text-sky-800 dark:bg-sky-950 dark:text-sky-200"
                    >Siguiente</span
                  >
                </div>
              </TableCell>
              <TableCell class="whitespace-normal">
                <span class="[overflow-wrap:anywhere]" :class="claseResuelta(subtarea)"
                  ><NombreRelacionado
                    v-if="subtarea.asignado"
                    tipo="persona"
                    :nombre="subtarea.asignado"
                  /><template v-else>{{ textoOVacio(subtarea.asignado) }}</template></span
                >
              </TableCell>
              <TableCell>
                <span :class="claseResuelta(subtarea)"
                  ><NombreRelacionado
                    v-if="subtarea.prioridad !== null"
                    tipo="prioridad"
                    :nombre="String(subtarea.prioridad)"
                  /><template v-else>{{ textoOVacio(subtarea.prioridad) }}</template></span
                >
              </TableCell>
              <TableCell class="whitespace-normal">
                <plantillaVencimiento.reuse :subtarea="subtarea" />
              </TableCell>
              <TableCell class="text-right">
                <plantillaAcciones.reuse :subtarea="subtarea" />
              </TableCell>
            </template>
          </TableRow>
          <TableRow v-if="idComentariosAbiertos === subtarea.id">
            <TableCell colspan="5" class="bg-muted/30 whitespace-normal">
              <plantillaComentarios.reuse :subtarea="subtarea" />
            </TableCell>
          </TableRow>
        </template>
      </TableBody>
    </Table>

    <!-- Sugerencias de personas compartidas por la fila de alta y la de edición. -->
    <datalist :id="idPersonas">
      <option v-for="persona in tienda.personas" :key="persona" :value="persona" />
    </datalist>

    <!-- Varias columnas solo con hueco de sobra (@2xl = 42rem, todas en una fila
         desde @4xl = 56rem); si no, apilado. -->
    <form
      v-if="anadiendo"
      class="mt-3 grid gap-3 @2xl:grid-cols-[1fr_12rem_7rem] @2xl:items-end @4xl:grid-cols-[1fr_10rem_6rem_17rem_auto]"
      novalidate
      @submit.prevent="guardar"
      @keydown.esc.stop.prevent="cancelarAlta"
    >
      <div class="flex min-w-0 flex-col gap-1.5">
        <Label :for="`${idBase}-nombre`">Nombre de la subtarea</Label>
        <Input
          :id="`${idBase}-nombre`"
          v-model="formulario.nombre"
          :maxlength="MAX_NOMBRE_SUBTAREA"
          required
          :aria-invalid="errorAlta === ERROR_NOMBRE_SUBTAREA_OBLIGATORIO ? 'true' : undefined"
          :aria-describedby="errorAlta ? `${idBase}-error` : undefined"
        />
      </div>
      <div class="flex min-w-0 flex-col gap-1.5">
        <Label :for="`${idBase}-asignado`">Persona asignada</Label>
        <Input
          :id="`${idBase}-asignado`"
          v-model="formulario.asignado"
          :maxlength="MAX_PERSONA"
          :list="idPersonas"
          autocomplete="off"
        />
      </div>
      <div class="flex min-w-0 flex-col gap-1.5">
        <Label :for="`${idBase}-prioridad`">Prioridad de la subtarea</Label>
        <Input
          :id="`${idBase}-prioridad`"
          v-model="formulario.prioridad"
          type="number"
          min="1"
          max="5"
          step="1"
          :aria-invalid="errorAlta === ERROR_PRIORIDAD ? 'true' : undefined"
        />
      </div>
      <div class="flex min-w-0 flex-col gap-1.5 @2xl:col-span-2 @4xl:col-span-1">
        <Label :for="`${idBase}-vencimiento`">Fecha de vencimiento de la subtarea</Label>
        <SelectorFechaHora
          :id="`${idBase}-vencimiento`"
          v-model="formulario.fechaVencimiento"
          etiqueta="Fecha de vencimiento de la subtarea"
          anulable
          :aria-invalid="errorAlta === ERROR_FECHA_VENCIMIENTO ? 'true' : undefined"
        />
      </div>
      <div class="flex gap-2">
        <Button type="submit" :disabled="guardando">Guardar</Button>
        <Button type="button" variant="outline" @click="cancelarAlta">Cancelar</Button>
      </div>
      <p
        v-if="errorAlta"
        :id="`${idBase}-error`"
        role="alert"
        class="text-destructive text-sm @2xl:col-span-3 @4xl:col-span-5"
      >
        {{ errorAlta }}
      </p>
    </form>
    <Button
      v-else
      :id="`${idBase}-anadir`"
      variant="outline"
      size="sm"
      class="mt-3"
      @click="abrirAlta"
    >
      <Plus aria-hidden="true" />
      Añadir subtarea
    </Button>
  </section>
</template>
