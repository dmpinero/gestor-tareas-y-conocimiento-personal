<script setup lang="ts">
import { ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { asignarPersonasServicio, listarPersonasServicio } from '@/api/personas'
import type { Persona } from '@/api/tipos'
import AvatarPersona from '@/componentes/compartido/AvatarPersona.vue'
import { CLASE_TARJETA, CLASE_TITULO_SECCION, CLASE_VACIO } from '@/componentes/cpos/estilos'
import { Button } from '@/componentes/ui/button'
import { useTiendaPersonas } from '@/stores/personas'

// Sección «Personas» de la página de un servicio: las personas asociadas y un
// formulario para elegirlas del catálogo. `personas` (v-model) es la lista del
// servicio, que la sección de CPOs usa para su formulario.
const props = defineProps<{ servicioId: number; personas: Persona[] }>()
const emit = defineEmits<{ 'update:personas': [personas: Persona[]] }>()

const tiendaPersonas = useTiendaPersonas()
const errorCarga = ref<string | null>(null)

// --- Elegir personas ---------------------------------------------------------------
const editando = ref(false)
const seleccion = ref<number[]>([])
const guardando = ref(false)
const errorEdicion = ref<string | null>(null)

async function empezarEdicion(): Promise<void> {
  seleccion.value = props.personas.map((p) => p.id)
  errorEdicion.value = null
  editando.value = true
  await tiendaPersonas.cargar()
}

async function guardar(): Promise<void> {
  guardando.value = true
  errorEdicion.value = null
  try {
    emit('update:personas', await asignarPersonasServicio(props.servicioId, seleccion.value))
    editando.value = false
  } catch (motivo) {
    errorEdicion.value = (motivo as Error).message
  } finally {
    guardando.value = false
  }
}

// Carga al montarse y al pasar a otro servicio (al final: usa el estado de arriba).
watch(
  () => props.servicioId,
  async (id) => {
    editando.value = false
    errorCarga.value = null
    try {
      const lista = await listarPersonasServicio(id)
      if (id === props.servicioId) emit('update:personas', lista)
    } catch (motivo) {
      errorCarga.value = (motivo as Error).message
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="mt-8" aria-labelledby="titulo-personas-servicio">
    <h3 id="titulo-personas-servicio" :class="CLASE_TITULO_SECCION">Personas</h3>
    <p v-if="errorCarga" class="text-destructive mt-2 text-sm" role="alert">{{ errorCarga }}</p>

    <form
      v-if="editando"
      aria-label="Elegir personas del servicio"
      :class="`${CLASE_TARJETA} mt-3 grid gap-3`"
      novalidate
      @submit.prevent="guardar"
    >
      <p v-if="tiendaPersonas.error" class="text-destructive text-sm" role="alert">
        {{ tiendaPersonas.error }}
      </p>
      <p
        v-else-if="!tiendaPersonas.cargando && tiendaPersonas.personas.length === 0"
        class="text-muted-foreground text-sm"
      >
        Todavía no hay personas.
        <RouterLink to="/personas" class="underline">Crea alguna en «Personas»</RouterLink>.
      </p>
      <fieldset v-else class="flex flex-wrap gap-x-4 gap-y-2">
        <legend class="sr-only">Personas del catálogo</legend>
        <label
          v-for="persona in tiendaPersonas.personas"
          :key="persona.id"
          :for="`persona-servicio-${persona.id}`"
          class="flex items-center gap-2 text-sm"
        >
          <input
            :id="`persona-servicio-${persona.id}`"
            v-model="seleccion"
            type="checkbox"
            class="accent-primary size-4"
            :value="persona.id"
          />
          {{ persona.nombre }}
        </label>
      </fieldset>
      <p v-if="errorEdicion" class="text-destructive text-sm" role="alert">{{ errorEdicion }}</p>
      <div class="flex gap-2">
        <Button type="submit" variant="success" :disabled="guardando">Guardar personas</Button>
        <Button type="button" variant="destructive" @click="editando = false">Cancelar</Button>
      </div>
    </form>

    <template v-else>
      <p v-if="personas.length === 0" :class="`${CLASE_VACIO} mt-2`">
        Este servicio todavía no tiene personas.
      </p>
      <ul v-else class="mt-3 flex flex-wrap gap-2" aria-label="Personas del servicio">
        <li
          v-for="persona in personas"
          :key="persona.id"
          class="bg-card hover:bg-accent inline-flex items-center gap-2 rounded-full border py-0.5 pr-3 pl-0.5 text-sm shadow-xs"
        >
          <span aria-hidden="true" class="inline-flex"
            ><AvatarPersona :nombre="persona.nombre"
          /></span>
          <RouterLink :to="`/personas/${persona.id}`" class="hover:underline">{{
            persona.nombre
          }}</RouterLink>
        </li>
      </ul>
      <Button type="button" variant="outline" size="sm" class="mt-3" @click="empezarEdicion">
        Elegir personas
      </Button>
    </template>
  </section>
</template>
