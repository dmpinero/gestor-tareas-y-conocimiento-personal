<script setup lang="ts">
import { Pencil, Plus } from '@lucide/vue'
import { ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { actualizarCpo, crearCpo, listarCposServicio } from '@/api/cpos'
import type { CpoDetalle, CpoResumen, Persona } from '@/api/tipos'
import BarraConsumoCpo from '@/componentes/cpos/BarraConsumoCpo.vue'
import DatosEconomicosCpo from '@/componentes/cpos/DatosEconomicosCpo.vue'
import FormularioCpo from '@/componentes/cpos/FormularioCpo.vue'
import { Button } from '@/componentes/ui/button'
import { colocarCpo, type DatosFormularioCpo } from '@/lib/cpos'

// Sección «CPOs» de la página de un servicio: sus CPOs con la barra de consumo y
// los datos económicos, el alta y la edición. Las personas de una CPO se eligen
// entre las del servicio (`personas`). La lista es un `v-model:cpos` para que la
// página la comparta (p. ej. al asignar horas pendientes a una CPO).
const props = defineProps<{ servicioId: number; personas: Persona[] }>()

const cpos = defineModel<CpoResumen[]>('cpos', { default: () => [] })
const errorCarga = ref<string | null>(null)

function colocar(cpo: CpoDetalle): void {
  cpos.value = colocarCpo(cpos.value, cpo)
}

const guardando = ref(false)
const errorFormulario = ref<string | null>(null)

// --- Alta --------------------------------------------------------------------------
const creando = ref(false)

function empezarAlta(): void {
  idEditando.value = null
  errorFormulario.value = null
  creando.value = true
}

async function crear(datos: DatosFormularioCpo): Promise<void> {
  guardando.value = true
  errorFormulario.value = null
  try {
    colocar(await crearCpo({ ...datos, servicio_id: props.servicioId }))
    creando.value = false
  } catch (motivo) {
    errorFormulario.value = (motivo as Error).message
  } finally {
    guardando.value = false
  }
}

// --- Edición -----------------------------------------------------------------------
const idEditando = ref<number | null>(null)

function empezarEdicion(cpo: CpoResumen): void {
  creando.value = false
  errorFormulario.value = null
  idEditando.value = cpo.id
}

async function actualizar(id: number, datos: DatosFormularioCpo): Promise<void> {
  guardando.value = true
  errorFormulario.value = null
  try {
    colocar(await actualizarCpo(id, datos))
    idEditando.value = null
  } catch (motivo) {
    errorFormulario.value = (motivo as Error).message
  } finally {
    guardando.value = false
  }
}

// Carga al montarse y al pasar a otro servicio (al final: usa el estado de arriba).
watch(
  () => props.servicioId,
  async (id) => {
    creando.value = false
    idEditando.value = null
    errorCarga.value = null
    try {
      const lista = await listarCposServicio(id)
      if (id === props.servicioId) cpos.value = lista
    } catch (motivo) {
      errorCarga.value = (motivo as Error).message
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="mt-8" aria-labelledby="titulo-cpos-servicio">
    <div class="flex items-center justify-between gap-2">
      <h3 id="titulo-cpos-servicio" class="text-lg font-semibold">CPOs</h3>
      <Button v-if="!creando" type="button" variant="outline" size="sm" @click="empezarAlta">
        <Plus aria-hidden="true" />
        Nueva CPO
      </Button>
    </div>
    <p v-if="errorCarga" class="text-destructive mt-2 text-sm" role="alert">{{ errorCarga }}</p>

    <FormularioCpo
      v-if="creando"
      class="mt-3"
      id-base="cpo-nueva"
      etiqueta="Crear CPO"
      texto-guardar="Crear CPO"
      :personas-disponibles="personas"
      :guardando="guardando"
      :error="errorFormulario"
      @guardar="crear"
      @cancelar="creando = false"
    />

    <p v-if="!errorCarga && cpos.length === 0" class="text-muted-foreground mt-2 text-sm">
      Este servicio todavía no tiene CPOs.
    </p>
    <ul v-else class="mt-3 grid gap-2" aria-label="CPOs del servicio">
      <li v-for="cpo in cpos" :key="cpo.id" data-cpo>
        <FormularioCpo
          v-if="idEditando === cpo.id"
          :id-base="`cpo-${cpo.id}`"
          :etiqueta="`Editar la CPO ${cpo.codigo}`"
          texto-guardar="Guardar"
          :personas-disponibles="personas"
          :inicial="{
            codigo: cpo.codigo,
            horas: cpo.horas,
            personas: cpo.personas.map((p) => p.id),
            descripcion: cpo.descripcion,
            tarifa: cpo.tarifa,
            facturado: cpo.facturado,
            observaciones: cpo.observaciones,
          }"
          :guardando="guardando"
          :error="errorFormulario"
          @guardar="(datos) => actualizar(cpo.id, datos)"
          @cancelar="idEditando = null"
        />
        <div v-else class="bg-background grid gap-2 rounded-md border p-3">
          <div class="flex items-center gap-2">
            <RouterLink
              :to="`/cpos/${cpo.id}`"
              class="min-w-0 flex-1 font-mono text-sm font-medium [overflow-wrap:anywhere] hover:underline"
              >{{ cpo.codigo }}</RouterLink
            >
            <Button
              type="button"
              size="icon"
              variant="ghost"
              :aria-label="`Editar la CPO ${cpo.codigo}`"
              @click="empezarEdicion(cpo)"
            >
              <Pencil aria-hidden="true" />
            </Button>
          </div>
          <p v-if="cpo.descripcion" class="text-sm [overflow-wrap:anywhere]">
            {{ cpo.descripcion }}
          </p>
          <BarraConsumoCpo :cpo="cpo" />
          <DatosEconomicosCpo :cpo="cpo" />
          <p class="text-muted-foreground text-xs">
            {{ cpo.personas.map((p) => p.nombre).join(', ') }}
          </p>
        </div>
      </li>
    </ul>
  </section>
</template>
