<script setup lang="ts">
import { Pencil, Trash2 } from '@lucide/vue'
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { actualizarDiagrama, crearDiagrama, eliminarDiagrama, listarDiagramas } from '@/api/gantt'
import type { DatosDiagramaGantt, DiagramaGanttResumen } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import {
  CLASE_FILA_CABECERA,
  CLASE_NUMERO,
  CLASE_SUPERFICIE,
  CLASE_VACIO,
  claseFila,
} from '@/componentes/cpos/estilos'
import FormularioDiagrama from '@/componentes/gantt/FormularioDiagrama.vue'
import { Button } from '@/componentes/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/componentes/ui/dialog'
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/componentes/ui/table'
import { formatearFechaHora } from '@/lib/fechas'
import { formatearDia } from '@/lib/gantt'

// Sección «Gantt» (Configuración): los diagramas de Gantt propios, con alta,
// edición del nombre y la descripción, y borrado con confirmación. Cada
// diagrama abre su editor.
const diagramas = ref<DiagramaGanttResumen[]>([])
const cargando = ref(true)
const error = ref<string | null>(null)

async function cargar(): Promise<void> {
  try {
    diagramas.value = await listarDiagramas()
    error.value = null
  } catch (motivo) {
    error.value = (motivo as Error).message
  } finally {
    cargando.value = false
  }
}

onMounted(cargar)

// --- Alta y edición, en una modal con el formulario ----------------------------
const formularioAbierto = ref(false)
const aEditar = ref<DiagramaGanttResumen | null>(null)
const guardando = ref(false)
const errorFormulario = ref<string | null>(null)

function abrirAlta(): void {
  aEditar.value = null
  errorFormulario.value = null
  formularioAbierto.value = true
}

function abrirEdicion(diagrama: DiagramaGanttResumen): void {
  aEditar.value = diagrama
  errorFormulario.value = null
  formularioAbierto.value = true
}

function cerrarFormulario(): void {
  formularioAbierto.value = false
}

async function guardar(datos: DatosDiagramaGantt): Promise<void> {
  guardando.value = true
  errorFormulario.value = null
  try {
    if (aEditar.value) await actualizarDiagrama(aEditar.value.id, datos)
    else await crearDiagrama(datos)
    formularioAbierto.value = false
    await cargar()
  } catch (motivo) {
    errorFormulario.value = (motivo as Error).message
  } finally {
    guardando.value = false
  }
}

// --- Eliminar, con confirmación ----------------------------------------------
const aEliminar = ref<DiagramaGanttResumen | null>(null)
const procesando = ref(false)
const errorDialogo = ref<string | null>(null)

function pedirEliminar(diagrama: DiagramaGanttResumen): void {
  errorDialogo.value = null
  aEliminar.value = diagrama
}

function alCambiarConfirmacion(abierta: boolean): void {
  if (abierta || procesando.value) return
  aEliminar.value = null
}

async function confirmarEliminar(): Promise<void> {
  const diagrama = aEliminar.value
  if (!diagrama || procesando.value) return
  procesando.value = true
  try {
    await eliminarDiagrama(diagrama.id)
    aEliminar.value = null
    await cargar()
  } catch (motivo) {
    errorDialogo.value = (motivo as Error).message
  } finally {
    procesando.value = false
  }
}
</script>

<template>
  <section class="max-w-6xl min-w-0">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h2 class="text-xl font-semibold">Gantt</h2>
      <Button variant="success" data-testid="nuevo-diagrama" @click="abrirAlta"
        >Nuevo diagrama</Button
      >
    </div>
    <p class="text-muted-foreground mt-1 text-sm">
      Diagramas de Gantt propios, con sus tareas, fechas y dependencias. Son independientes de las
      tareas de «Mi trabajo».
    </p>

    <p v-if="error" class="text-destructive mt-4 text-sm" role="alert">{{ error }}</p>
    <p v-else-if="cargando" :class="`${CLASE_VACIO} mt-4`">Cargando diagramas…</p>
    <p v-else-if="diagramas.length === 0" :class="`${CLASE_VACIO} mt-4`">
      Todavía no hay diagramas.
    </p>
    <!-- La tabla va en su propia superficie, como la de «Mi trabajo». -->
    <div v-else :class="`${CLASE_SUPERFICIE} mt-4 overflow-hidden`">
      <div class="relative w-full overflow-x-auto">
        <table class="w-full caption-bottom text-sm" aria-label="Diagramas de Gantt">
          <TableHeader class="bg-muted">
            <TableRow :class="CLASE_FILA_CABECERA">
              <TableHead scope="col" class="pl-3">Nombre</TableHead>
              <TableHead scope="col">Descripción</TableHead>
              <TableHead scope="col" class="text-right">Tareas</TableHead>
              <TableHead scope="col">Inicio</TableHead>
              <TableHead scope="col">Fin</TableHead>
              <TableHead scope="col">Actualizado</TableHead>
              <TableHead scope="col"><span class="sr-only">Acciones</span></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow
              v-for="(diagrama, indice) in diagramas"
              :key="diagrama.id"
              data-diagrama
              :class="claseFila(indice)"
            >
              <TableCell class="min-w-40 pl-3 font-medium whitespace-normal">
                <RouterLink :to="`/gantt/${diagrama.id}`" class="hover:underline">{{
                  diagrama.nombre
                }}</RouterLink>
              </TableCell>
              <TableCell
                class="text-muted-foreground max-w-md min-w-48 whitespace-normal [overflow-wrap:anywhere]"
                >{{ diagrama.descripcion ?? '—' }}</TableCell
              >
              <TableCell :class="CLASE_NUMERO">{{ diagrama.num_tareas }}</TableCell>
              <TableCell class="tabular-nums">{{ formatearDia(diagrama.inicio) }}</TableCell>
              <TableCell class="tabular-nums">{{ formatearDia(diagrama.fin) }}</TableCell>
              <TableCell class="tabular-nums">{{
                formatearFechaHora(diagrama.actualizado)
              }}</TableCell>
              <TableCell class="w-0 pr-3 text-right whitespace-nowrap">
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  class="size-8"
                  :aria-label="`Editar ${diagrama.nombre}`"
                  :title="`Editar ${diagrama.nombre}`"
                  @click="abrirEdicion(diagrama)"
                >
                  <Pencil aria-hidden="true" />
                </Button>
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  class="text-destructive size-8"
                  :aria-label="`Eliminar ${diagrama.nombre}`"
                  :title="`Eliminar ${diagrama.nombre}`"
                  @click="pedirEliminar(diagrama)"
                >
                  <Trash2 aria-hidden="true" />
                </Button>
              </TableCell>
            </TableRow>
          </TableBody>
        </table>
      </div>
    </div>

    <Dialog :open="formularioAbierto" @update:open="(abierto) => !abierto && cerrarFormulario()">
      <DialogContent sin-aspa class="flex max-w-lg flex-col gap-0 overflow-hidden p-0">
        <DialogHeader class="p-4">
          <DialogTitle>{{ aEditar ? 'Editar diagrama' : 'Nuevo diagrama' }}</DialogTitle>
          <DialogDescription class="sr-only">Nombre y descripción del diagrama.</DialogDescription>
        </DialogHeader>
        <FormularioDiagrama
          :id-base="aEditar ? 'diagrama-editado' : 'diagrama-nuevo'"
          :etiqueta="aEditar ? 'Editar diagrama' : 'Crear diagrama'"
          :texto-guardar="aEditar ? 'Guardar' : 'Crear diagrama'"
          :inicial="
            aEditar ? { nombre: aEditar.nombre, descripcion: aEditar.descripcion } : undefined
          "
          :guardando="guardando"
          :error="errorFormulario"
          @guardar="guardar"
          @cancelar="cerrarFormulario"
        />
      </DialogContent>
    </Dialog>

    <DialogoConfirmacion
      :abierto="aEliminar !== null"
      :titulo="`¿Eliminar el diagrama ${aEliminar?.nombre ?? ''}?`"
      descripcion="Se borrarán también sus tareas y dependencias. No se puede deshacer."
      texto-confirmar="Eliminar"
      :procesando="procesando"
      :error="errorDialogo"
      @update:abierto="alCambiarConfirmacion"
      @confirmar="confirmarEliminar"
    />
  </section>
</template>
