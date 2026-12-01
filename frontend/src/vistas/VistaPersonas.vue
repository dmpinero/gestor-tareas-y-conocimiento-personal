<script setup lang="ts">
import { Pencil, Trash2, UserRound } from '@lucide/vue'
import { nextTick, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import type { Persona } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { validarNombrePersona } from '@/lib/cpos'
import { useTiendaPersonas } from '@/stores/personas'

// Sección «Personas»: el catálogo de personas (el mismo que usan las tareas),
// con alta, renombrado y borrado. Cada persona enlaza a su histórico de consumo.
const ID_NUEVA = 'nombre-persona-nueva'

const tienda = useTiendaPersonas()

onMounted(() => {
  void tienda.cargar()
})

async function enfocarPorId(id: string): Promise<void> {
  await nextTick()
  document.getElementById(id)?.focus()
}

// --- Alta ---------------------------------------------------------------------
// Sin `maxlength`: así se ve el mensaje del límite en vez de cortar lo pegado.
const nombreNuevo = ref('')
const errorNuevo = ref<string | null>(null)
const guardando = ref(false)

async function crear(): Promise<void> {
  const validacion = validarNombrePersona(nombreNuevo.value)
  errorNuevo.value = 'error' in validacion ? validacion.error : null
  if ('error' in validacion) return
  guardando.value = true
  const creada = await tienda.crear(validacion.nombre)
  guardando.value = false
  if (creada) nombreNuevo.value = ''
}

// --- Renombrar en línea ---------------------------------------------------------
const idEditando = ref<number | null>(null)
const nombreEditando = ref('')
const errorEdicion = ref<string | null>(null)

async function empezarEdicion(persona: Persona): Promise<void> {
  idEditando.value = persona.id
  nombreEditando.value = persona.nombre
  errorEdicion.value = null
  await enfocarPorId(`nombre-persona-${persona.id}`)
}

function cancelarEdicion(): void {
  idEditando.value = null
  errorEdicion.value = null
}

async function guardar(persona: Persona): Promise<void> {
  const validacion = validarNombrePersona(nombreEditando.value)
  errorEdicion.value = 'error' in validacion ? validacion.error : null
  if ('error' in validacion) return
  if (await tienda.renombrar(persona.id, validacion.nombre)) idEditando.value = null
  else errorEdicion.value = tienda.error
}

// --- Eliminar, con confirmación ----------------------------------------------
// El botón que abrió la confirmación desaparece al borrar: el foco va al campo
// de alta en vez de perderse en el <body>.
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
  await enfocarPorId(ID_NUEVA)
}

function alDevolverFoco(evento: Event): void {
  if (!devolverFoco) return
  evento.preventDefault()
  document.getElementById(ID_NUEVA)?.focus()
  devolverFoco = false
}
</script>

<template>
  <section class="max-w-3xl">
    <h2 class="text-xl font-semibold">Personas</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Las personas se asocian a los servicios y consumen horas de sus CPOs. Son las mismas que se
      asignan a las tareas.
    </p>

    <form
      aria-label="Crear persona"
      class="mt-6 flex flex-wrap items-end gap-2"
      novalidate
      @submit.prevent="crear"
    >
      <div class="grid min-w-0 flex-1 gap-1.5">
        <Label :for="ID_NUEVA">Nombre y apellidos</Label>
        <Input
          :id="ID_NUEVA"
          v-model="nombreNuevo"
          required
          autocomplete="off"
          :aria-invalid="errorNuevo ? true : undefined"
        />
      </div>
      <Button type="submit" :disabled="guardando">Crear persona</Button>
    </form>
    <p v-if="errorNuevo" class="text-destructive mt-2 text-sm" role="alert">{{ errorNuevo }}</p>

    <p
      v-if="tienda.error && idEditando === null"
      class="text-destructive mt-4 text-sm"
      role="alert"
    >
      {{ tienda.error }}
    </p>

    <p
      v-if="!tienda.cargando && tienda.personas.length === 0"
      class="text-muted-foreground mt-6 text-sm"
    >
      Todavía no hay personas.
    </p>

    <ul v-else class="mt-6 grid gap-2" aria-label="Personas">
      <li
        v-for="persona in tienda.personas"
        :key="persona.id"
        data-persona
        class="bg-background flex items-center gap-2 rounded-md border p-2"
      >
        <form
          v-if="idEditando === persona.id"
          :aria-label="`Renombrar a ${persona.nombre}`"
          class="flex flex-1 flex-wrap items-center gap-2"
          novalidate
          @submit.prevent="guardar(persona)"
        >
          <Input
            :id="`nombre-persona-${persona.id}`"
            v-model="nombreEditando"
            class="min-w-0 flex-1"
            required
            autocomplete="off"
            :aria-label="`Nuevo nombre de ${persona.nombre}`"
            :aria-invalid="errorEdicion ? true : undefined"
            @keydown.esc="cancelarEdicion"
          />
          <Button type="submit" size="sm">Guardar</Button>
          <Button type="button" size="sm" variant="outline" @click="cancelarEdicion">
            Cancelar
          </Button>
          <p v-if="errorEdicion" class="text-destructive w-full text-sm" role="alert">
            {{ errorEdicion }}
          </p>
        </form>
        <template v-else>
          <UserRound class="ml-1 size-4 shrink-0 text-sky-500" aria-hidden="true" />
          <RouterLink
            :to="`/personas/${persona.id}`"
            class="min-w-0 flex-1 px-1 text-sm [overflow-wrap:anywhere] hover:underline"
            >{{ persona.nombre }}</RouterLink
          >
          <Button
            type="button"
            size="icon"
            variant="ghost"
            :aria-label="`Renombrar a ${persona.nombre}`"
            @click="empezarEdicion(persona)"
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            type="button"
            size="icon"
            variant="ghost"
            :aria-label="`Eliminar a ${persona.nombre}`"
            @click="pedirEliminar(persona)"
          >
            <Trash2 aria-hidden="true" />
          </Button>
        </template>
      </li>
    </ul>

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
