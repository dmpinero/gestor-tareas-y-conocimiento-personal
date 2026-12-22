<script setup lang="ts">
import { Pencil, Plus, Trash2 } from '@lucide/vue'
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { actualizarDiagrama, crearDiagrama, eliminarDiagrama, listarDiagramas } from '@/api/gantt'
import type { DatosDiagramaGantt, DiagramaGanttResumen } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import TablaDatos, { type ColumnaTabla } from '@/componentes/compartido/TablaDatos.vue'
import FormularioDiagrama from '@/componentes/gantt/FormularioDiagrama.vue'
import { Button } from '@/componentes/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/componentes/ui/dialog'
import {
  compararConNulosAlFinal,
  compararNumero,
  compararTexto,
} from '@/composables/useOrdenacionTabla'
import { formatearFechaHora } from '@/lib/fechas'
import { formatearDia } from '@/lib/gantt'

// Sección «Gantt» (Configuración): los diagramas de Gantt propios en la tabla
// común (buscador y orden por cada columna), con alta, edición del nombre y la
// descripción, y borrado con confirmación. Cada diagrama abre su editor.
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

// Las fechas llegan en ISO («YYYY-MM-DD» o con hora): se comparan por su valor.
function compararFecha(a: string, b: string): number {
  return compararNumero(new Date(a).getTime(), new Date(b).getTime())
}

const COLUMNAS: ColumnaTabla<DiagramaGanttResumen>[] = [
  {
    clave: 'nombre',
    titulo: 'Nombre',
    ordenar: (a, b) => compararTexto(a.nombre, b.nombre),
    clase: 'min-w-40 font-medium',
  },
  {
    clave: 'descripcion',
    titulo: 'Descripción',
    ordenar: compararConNulosAlFinal((diagrama) => diagrama.descripcion, compararTexto),
    clase: 'text-muted-foreground max-w-md min-w-48 [overflow-wrap:anywhere]',
  },
  {
    clave: 'num_tareas',
    titulo: 'Tareas',
    numerica: true,
    ordenar: (a, b) => compararNumero(a.num_tareas, b.num_tareas),
  },
  {
    clave: 'inicio',
    titulo: 'Inicio',
    ordenar: compararConNulosAlFinal((diagrama) => diagrama.inicio, compararFecha),
    valor: (diagrama) => formatearDia(diagrama.inicio),
    clase: 'tabular-nums',
  },
  {
    clave: 'fin',
    titulo: 'Fin',
    ordenar: compararConNulosAlFinal((diagrama) => diagrama.fin, compararFecha),
    valor: (diagrama) => formatearDia(diagrama.fin),
    clase: 'tabular-nums',
  },
  {
    clave: 'actualizado',
    titulo: 'Actualizado',
    ordenar: (a, b) => compararFecha(a.actualizado, b.actualizado),
    valor: (diagrama) => formatearFechaHora(diagrama.actualizado),
    clase: 'tabular-nums',
  },
]

function textoBusqueda(diagrama: DiagramaGanttResumen): Array<string | null> {
  return [diagrama.nombre, diagrama.descripcion]
}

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
  <section class="w-full min-w-0">
    <h2 class="text-xl font-semibold">Gantt</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Diagramas de Gantt propios, con sus tareas, fechas y dependencias. Son independientes de las
      tareas de «Mi trabajo».
    </p>

    <p v-if="error" class="text-destructive mt-4 text-sm" role="alert">{{ error }}</p>

    <TablaDatos
      class="mt-4"
      :filas="diagramas"
      :columnas="COLUMNAS"
      :clave-fila="(diagrama) => diagrama.id"
      :texto-busqueda="textoBusqueda"
      etiqueta="Diagramas de Gantt"
      nombre-plural="diagramas"
      nombre-singular="diagrama"
      :orden-inicial="{ clave: 'nombre', direccion: 'asc' }"
      :cargando="cargando"
      vacio="Todavía no hay diagramas."
      :sin-resultados="(termino) => `Ningún diagrama coincide con «${termino}».`"
      :atributos-fila="() => ({ 'data-diagrama': '' })"
    >
      <template #barra>
        <Button variant="success" data-testid="nuevo-diagrama" @click="abrirAlta">
          <Plus aria-hidden="true" />Nuevo diagrama
        </Button>
      </template>
      <template #celda-nombre="{ fila }">
        <RouterLink :to="`/gantt/${fila.id}`" class="hover:underline">{{ fila.nombre }}</RouterLink>
      </template>
      <template #acciones="{ fila }">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          class="size-8"
          :aria-label="`Editar ${fila.nombre}`"
          :title="`Editar ${fila.nombre}`"
          @click="abrirEdicion(fila)"
        >
          <Pencil aria-hidden="true" />
        </Button>
        <Button
          type="button"
          size="icon"
          variant="ghost"
          class="text-destructive size-8"
          :aria-label="`Eliminar ${fila.nombre}`"
          :title="`Eliminar ${fila.nombre}`"
          @click="pedirEliminar(fila)"
        >
          <Trash2 aria-hidden="true" />
        </Button>
      </template>
    </TablaDatos>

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
