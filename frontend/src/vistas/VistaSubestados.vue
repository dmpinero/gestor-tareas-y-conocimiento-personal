<script setup lang="ts">
import { ArrowLeft, Pencil, Plus, Trash2 } from '@lucide/vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import type { ElementoCatalogo } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import TablaDatos, { type ColumnaTabla } from '@/componentes/compartido/TablaDatos.vue'
import { Button } from '@/componentes/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/componentes/ui/dialog'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { compararTexto } from '@/composables/useOrdenacionTabla'
import { CLASE_PILDORA, colorEtiqueta } from '@/lib/coloresTarea'
import { useTiendaSubestados } from '@/stores/subestados'

// Catálogo de subestados de Ajustes (como mucho uno por tarea), en la tabla
// común, con alta y renombrado en una modal. También se dan de alta desde el
// formulario de la tarea, como las etiquetas.
const LONGITUD_MAXIMA = 50
const ID_BOTON_NUEVO = 'boton-nuevo-subestado'
const ID_CAMPO = 'nombre-subestado-nuevo'

const tienda = useTiendaSubestados()

onMounted(() => {
  void tienda.cargar()
})

const COLUMNAS: ColumnaTabla<ElementoCatalogo>[] = [
  { clave: 'nombre', titulo: 'Nombre', ordenar: (a, b) => compararTexto(a.nombre, b.nombre) },
]

// Devuelve el mensaje de error del nombre recortado, o `null` si es válido.
function validarNombre(nombre: string): string | null {
  if (nombre.length === 0) return 'El nombre del subestado es obligatorio.'
  if (nombre.length > LONGITUD_MAXIMA) {
    return `El nombre del subestado no puede superar los ${LONGITUD_MAXIMA} caracteres.`
  }
  return null
}

// --- Alta y renombrado, en una modal --------------------------------------------
const formularioAbierto = ref(false)
const aRenombrar = ref<ElementoCatalogo | null>(null)
const nombre = ref('')
const errorFormulario = ref<string | null>(null)
const guardando = ref(false)

const etiquetaFormulario = computed(() =>
  aRenombrar.value ? `Renombrar subestado ${aRenombrar.value.nombre}` : 'Añadir subestado',
)

async function abrirFormulario(subestado: ElementoCatalogo | null): Promise<void> {
  aRenombrar.value = subestado
  nombre.value = subestado?.nombre ?? ''
  errorFormulario.value = null
  formularioAbierto.value = true
  await nextTick()
  document.getElementById(ID_CAMPO)?.focus()
}

function cerrarFormulario(): void {
  if (guardando.value) return
  formularioAbierto.value = false
}

async function guardar(): Promise<void> {
  const recortado = nombre.value.trim()
  errorFormulario.value = validarNombre(recortado)
  if (errorFormulario.value) return
  guardando.value = true
  const correcto = aRenombrar.value
    ? await tienda.renombrar(aRenombrar.value.id, recortado)
    : Boolean(await tienda.crear(recortado))
  guardando.value = false
  if (correcto) formularioAbierto.value = false
  else errorFormulario.value = tienda.error
}

// --- Eliminar, con confirmación ----------------------------------------------
// El botón que abrió la confirmación desaparece al borrar: el foco va a «Nuevo
// subestado» en vez de perderse en el <body>.
const aEliminar = ref<ElementoCatalogo | null>(null)
const procesando = ref(false)
const errorDialogo = ref<string | null>(null)
let devolverFoco = false

function pedirEliminar(subestado: ElementoCatalogo): void {
  errorDialogo.value = null
  aEliminar.value = subestado
}

function alCambiarConfirmacion(abierta: boolean): void {
  if (abierta || procesando.value) return
  aEliminar.value = null
}

async function confirmarEliminar(): Promise<void> {
  const subestado = aEliminar.value
  if (!subestado || procesando.value) return
  procesando.value = true
  const correcto = await tienda.eliminar(subestado.id)
  procesando.value = false
  if (!correcto) {
    errorDialogo.value = tienda.error
    return
  }
  devolverFoco = true
  aEliminar.value = null
}

function alDevolverFoco(evento: Event): void {
  if (!devolverFoco) return
  evento.preventDefault()
  document.getElementById(ID_BOTON_NUEVO)?.focus()
  devolverFoco = false
}
</script>

<template>
  <section class="w-full min-w-0">
    <RouterLink
      to="/ajustes"
      class="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />
      Volver a Ajustes
    </RouterLink>
    <h2 class="mt-2 text-xl font-semibold">Subestados</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Cada tarea puede tener como mucho un subestado. También se crean al escribir uno nuevo en el
      formulario de la tarea.
    </p>

    <p
      v-if="tienda.error && !formularioAbierto && aEliminar === null"
      class="text-destructive mt-2 text-sm"
      role="alert"
    >
      {{ tienda.error }}
    </p>

    <TablaDatos
      class="mt-4"
      :filas="tienda.subestados"
      :columnas="COLUMNAS"
      :clave-fila="(subestado) => subestado.id"
      :texto-busqueda="(subestado) => [subestado.nombre]"
      etiqueta="Subestados"
      nombre-plural="subestados"
      nombre-singular="subestado"
      :orden-inicial="{ clave: 'nombre', direccion: 'asc' }"
      :cargando="tienda.cargando"
      vacio="Todavía no hay subestados."
      :sin-resultados="(termino) => `Ningún subestado coincide con «${termino}».`"
      :atributos-fila="() => ({ 'data-subestado': '' })"
    >
      <template #barra>
        <Button :id="ID_BOTON_NUEVO" type="button" variant="success" @click="abrirFormulario(null)">
          <Plus aria-hidden="true" />Nuevo subestado
        </Button>
      </template>
      <template #celda-nombre="{ fila }">
        <span
          data-testid="pildora-subestado"
          :class="`${CLASE_PILDORA} ${colorEtiqueta(fila.nombre)} [overflow-wrap:anywhere]`"
          >{{ fila.nombre }}</span
        >
      </template>
      <template #acciones="{ fila }">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          class="size-8"
          :aria-label="`Renombrar subestado ${fila.nombre}`"
          :title="`Renombrar subestado ${fila.nombre}`"
          @click="abrirFormulario(fila)"
        >
          <Pencil aria-hidden="true" />
        </Button>
        <Button
          type="button"
          size="icon"
          variant="ghost"
          class="text-destructive size-8"
          :aria-label="`Eliminar subestado ${fila.nombre}`"
          :title="`Eliminar subestado ${fila.nombre}`"
          @click="pedirEliminar(fila)"
        >
          <Trash2 aria-hidden="true" />
        </Button>
      </template>
    </TablaDatos>

    <Dialog :open="formularioAbierto" @update:open="(abierto) => !abierto && cerrarFormulario()">
      <DialogContent sin-aspa class="flex max-w-lg flex-col gap-0 overflow-hidden p-0">
        <DialogHeader class="p-4">
          <DialogTitle>{{ aRenombrar ? 'Renombrar subestado' : 'Nuevo subestado' }}</DialogTitle>
          <DialogDescription class="sr-only">Nombre del subestado.</DialogDescription>
        </DialogHeader>
        <form
          :aria-label="etiquetaFormulario"
          class="flex flex-col gap-4 px-4 pb-4"
          novalidate
          @submit.prevent="guardar"
        >
          <div class="flex flex-col gap-1.5">
            <Label :for="ID_CAMPO">Nombre del subestado</Label>
            <Input
              :id="ID_CAMPO"
              v-model="nombre"
              required
              :maxlength="LONGITUD_MAXIMA"
              autocomplete="off"
              :aria-label="
                aRenombrar ? `Nuevo nombre del subestado ${aRenombrar.nombre}` : undefined
              "
              :aria-invalid="errorFormulario ? true : undefined"
            />
            <p v-if="errorFormulario" class="text-destructive text-sm" role="alert">
              {{ errorFormulario }}
            </p>
          </div>
          <div class="flex justify-end gap-2">
            <Button type="button" variant="outline" @click="cerrarFormulario">Cancelar</Button>
            <Button type="submit" variant="success" :disabled="guardando">{{
              aRenombrar ? 'Guardar' : 'Añadir subestado'
            }}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>

    <DialogoConfirmacion
      :abierto="aEliminar !== null"
      :titulo="`¿Eliminar el subestado ${aEliminar?.nombre ?? ''}?`"
      descripcion="Las tareas que lo tengan quedarán sin subestado."
      texto-confirmar="Eliminar"
      :procesando="procesando"
      :error="errorDialogo"
      @update:abierto="alCambiarConfirmacion"
      @confirmar="confirmarEliminar"
      @cierre-foco="alDevolverFoco"
    />
  </section>
</template>
