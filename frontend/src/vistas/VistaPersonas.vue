<script setup lang="ts">
import { Pencil, Plus, Trash2 } from '@lucide/vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import type { Persona } from '@/api/tipos'
import AvatarPersona from '@/componentes/compartido/AvatarPersona.vue'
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
import { validarNombrePersona } from '@/lib/cpos'
import { useTiendaPersonas } from '@/stores/personas'

// Sección «Personas»: el catálogo de personas (el mismo que usan las tareas) en
// la tabla común, con alta y renombrado en una modal y borrado con confirmación.
// Cada persona enlaza a su histórico de consumo.
const ID_BOTON_NUEVA = 'boton-nueva-persona'
const ID_CAMPO = 'nombre-persona'

const tienda = useTiendaPersonas()

onMounted(() => {
  void tienda.cargar()
})

const COLUMNAS: ColumnaTabla<Persona>[] = [
  { clave: 'nombre', titulo: 'Nombre', ordenar: (a, b) => compararTexto(a.nombre, b.nombre) },
]

// --- Alta y renombrado, en una modal --------------------------------------------
// Sin `maxlength`: así se ve el mensaje del límite en vez de cortar lo pegado.
const formularioAbierto = ref(false)
const aRenombrar = ref<Persona | null>(null)
const nombre = ref('')
const errorFormulario = ref<string | null>(null)
const guardando = ref(false)

const etiquetaFormulario = computed(() =>
  aRenombrar.value ? `Renombrar a ${aRenombrar.value.nombre}` : 'Crear persona',
)

async function abrirFormulario(persona: Persona | null): Promise<void> {
  aRenombrar.value = persona
  nombre.value = persona?.nombre ?? ''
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
  const validacion = validarNombrePersona(nombre.value)
  errorFormulario.value = 'error' in validacion ? validacion.error : null
  if ('error' in validacion) return
  guardando.value = true
  const correcto = aRenombrar.value
    ? await tienda.renombrar(aRenombrar.value.id, validacion.nombre)
    : Boolean(await tienda.crear(validacion.nombre))
  guardando.value = false
  if (correcto) formularioAbierto.value = false
  else errorFormulario.value = tienda.error
}

// --- Eliminar, con confirmación ----------------------------------------------
// El botón que abrió la confirmación desaparece al borrar: el foco va a «Nueva
// persona» en vez de perderse en el <body>.
const aEliminar = ref<Persona | null>(null)
const procesando = ref(false)
const errorDialogo = ref<string | null>(null)
let devolverFoco = false

function pedirEliminar(persona: Persona): void {
  errorDialogo.value = null
  aEliminar.value = persona
}

function alCambiarConfirmacion(abierta: boolean): void {
  if (abierta || procesando.value) return
  aEliminar.value = null
}

async function confirmarEliminar(): Promise<void> {
  const persona = aEliminar.value
  if (!persona || procesando.value) return
  procesando.value = true
  const correcto = await tienda.eliminar(persona.id)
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
  document.getElementById(ID_BOTON_NUEVA)?.focus()
  devolverFoco = false
}
</script>

<template>
  <section class="w-full min-w-0">
    <h2 class="text-xl font-semibold">Personas</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Las personas se asocian a los servicios y consumen horas de sus CPOs. Son las mismas que se
      asignan a las tareas.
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
      :filas="tienda.personas"
      :columnas="COLUMNAS"
      :clave-fila="(persona) => persona.id"
      :texto-busqueda="(persona) => [persona.nombre]"
      etiqueta="Personas"
      nombre-plural="personas"
      nombre-singular="persona"
      :orden-inicial="{ clave: 'nombre', direccion: 'asc' }"
      :cargando="tienda.cargando"
      vacio="Todavía no hay personas."
      :sin-resultados="(termino) => `Ninguna persona coincide con «${termino}».`"
    >
      <template #barra>
        <Button :id="ID_BOTON_NUEVA" type="button" variant="success" @click="abrirFormulario(null)">
          <Plus aria-hidden="true" />Nueva persona
        </Button>
      </template>
      <template #celda-nombre="{ fila }">
        <span class="flex items-center gap-2">
          <span aria-hidden="true" class="inline-flex"
            ><AvatarPersona :nombre="fila.nombre"
          /></span>
          <RouterLink
            :to="`/personas/${fila.id}`"
            class="min-w-0 font-medium [overflow-wrap:anywhere] hover:underline"
            >{{ fila.nombre }}</RouterLink
          >
        </span>
      </template>
      <template #acciones="{ fila }">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          class="size-8"
          :aria-label="`Renombrar a ${fila.nombre}`"
          :title="`Renombrar a ${fila.nombre}`"
          @click="abrirFormulario(fila)"
        >
          <Pencil aria-hidden="true" />
        </Button>
        <Button
          type="button"
          size="icon"
          variant="ghost"
          class="text-destructive size-8"
          :aria-label="`Eliminar a ${fila.nombre}`"
          :title="`Eliminar a ${fila.nombre}`"
          @click="pedirEliminar(fila)"
        >
          <Trash2 aria-hidden="true" />
        </Button>
      </template>
    </TablaDatos>

    <Dialog :open="formularioAbierto" @update:open="(abierto) => !abierto && cerrarFormulario()">
      <DialogContent sin-aspa class="flex max-w-lg flex-col gap-0 overflow-hidden p-0">
        <DialogHeader class="p-4">
          <DialogTitle>{{ aRenombrar ? 'Renombrar persona' : 'Nueva persona' }}</DialogTitle>
          <DialogDescription class="sr-only">Nombre y apellidos de la persona.</DialogDescription>
        </DialogHeader>
        <form
          :aria-label="etiquetaFormulario"
          class="flex flex-col gap-4 px-4 pb-4"
          novalidate
          @submit.prevent="guardar"
        >
          <div class="flex flex-col gap-1.5">
            <Label :for="ID_CAMPO">Nombre y apellidos</Label>
            <Input
              :id="ID_CAMPO"
              v-model="nombre"
              required
              autocomplete="off"
              :aria-invalid="errorFormulario ? true : undefined"
            />
            <p v-if="errorFormulario" class="text-destructive text-sm" role="alert">
              {{ errorFormulario }}
            </p>
          </div>
          <div class="flex justify-end gap-2">
            <Button type="button" variant="outline" @click="cerrarFormulario">Cancelar</Button>
            <Button type="submit" variant="success" :disabled="guardando">{{
              aRenombrar ? 'Guardar' : 'Crear persona'
            }}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>

    <DialogoConfirmacion
      :abierto="aEliminar !== null"
      :titulo="`¿Eliminar a ${aEliminar?.nombre ?? ''}?`"
      descripcion="Solo se puede eliminar si no tiene tareas, servicios, CPOs ni consumos."
      texto-confirmar="Eliminar"
      :procesando="procesando"
      :error="errorDialogo"
      @update:abierto="alCambiarConfirmacion"
      @confirmar="confirmarEliminar"
      @cierre-foco="alDevolverFoco"
    />
  </section>
</template>
