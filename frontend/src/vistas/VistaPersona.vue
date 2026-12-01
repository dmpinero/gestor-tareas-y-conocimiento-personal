<script setup lang="ts">
import { ArrowLeft } from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { listarConsumosPersona } from '@/api/personas'
import type { ConsumoPersona } from '@/api/tipos'
import { agruparPorMes, formatearHoras, formatearMes, sumarHoras } from '@/lib/cpos'
import { useTiendaPersonas } from '@/stores/personas'
import { etiquetaServicio } from '@/stores/servicios'

// Histórico de consumo de una persona: mes a mes (de más reciente a más
// antiguo), cada consumo con su CPO y servicio, el total de cada mes y el total
// general. El nombre sale del catálogo de personas.
const props = defineProps<{ id: string }>()

const tienda = useTiendaPersonas()
const idPersona = computed(() => (/^\d+$/.test(props.id) ? Number(props.id) : null))
const persona = computed(() => tienda.personas.find((p) => p.id === idPersona.value) ?? null)

type Estado = 'cargando' | 'listo' | 'no-encontrada' | 'error'
const estado = ref<Estado>('cargando')
const errorCarga = ref<string | null>(null)
const consumos = ref<ConsumoPersona[]>([])

const meses = computed(() => agruparPorMes(consumos.value))
const totalGeneral = computed(() => sumarHoras(consumos.value))

watch(
  idPersona,
  async (id) => {
    if (id === null) {
      estado.value = 'no-encontrada'
      return
    }
    estado.value = 'cargando'
    try {
      const [lista] = await Promise.all([listarConsumosPersona(id), tienda.cargar()])
      if (id !== idPersona.value) return
      consumos.value = lista
      estado.value = 'listo'
    } catch (motivo) {
      if (id !== idPersona.value) return
      if (motivo instanceof ErrorApi && motivo.estado === 404) estado.value = 'no-encontrada'
      else {
        errorCarga.value = (motivo as Error).message
        estado.value = 'error'
      }
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="max-w-3xl">
    <RouterLink
      to="/personas"
      class="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />
      Volver a Personas
    </RouterLink>

    <h2 v-if="estado === 'no-encontrada'" class="mt-2 text-xl font-semibold">
      Persona no encontrada
    </h2>
    <p v-else-if="estado === 'error'" class="text-destructive mt-4 text-sm" role="alert">
      {{ errorCarga }}
    </p>

    <template v-else-if="estado === 'listo'">
      <h2 class="mt-2 text-xl font-semibold [overflow-wrap:anywhere]">
        {{ persona?.nombre ?? `Persona ${id}` }}
      </h2>
      <p class="text-muted-foreground mt-1 text-sm">Histórico de horas consumidas de las CPOs.</p>

      <p v-if="consumos.length === 0" class="text-muted-foreground mt-6 text-sm">
        Todavía no hay consumos.
      </p>
      <template v-else>
        <p class="mt-4 text-sm font-medium" data-testid="total-general">
          Total general: {{ formatearHoras(totalGeneral) }} h
        </p>
        <section
          v-for="grupo in meses"
          :key="grupo.mes"
          data-mes
          class="bg-background mt-4 rounded-md border p-4"
        >
          <h3 class="font-semibold">{{ formatearMes(grupo.mes) }}</h3>
          <table class="mt-2 w-full text-sm">
            <thead class="text-muted-foreground text-left">
              <tr>
                <th scope="col" class="py-1 font-medium">CPO</th>
                <th scope="col" class="py-1 font-medium">Servicio</th>
                <th scope="col" class="py-1 text-right font-medium">Horas</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="consumo in grupo.elementos" :key="consumo.id" class="border-t">
                <td class="py-1.5 font-mono">
                  <RouterLink :to="`/cpos/${consumo.cpo.id}`" class="hover:underline">{{
                    consumo.cpo.codigo
                  }}</RouterLink>
                </td>
                <td class="py-1.5 [overflow-wrap:anywhere]">
                  <RouterLink
                    :to="`/servicios/${consumo.cpo.servicio.id}`"
                    class="hover:underline"
                    >{{ etiquetaServicio(consumo.cpo.servicio) }}</RouterLink
                  >
                </td>
                <td class="py-1.5 text-right tabular-nums">{{ formatearHoras(consumo.horas) }}</td>
              </tr>
            </tbody>
            <tfoot>
              <tr class="border-t font-medium">
                <th scope="row" colspan="2" class="py-1.5 text-left">Total del mes</th>
                <td class="py-1.5 text-right tabular-nums" data-testid="total-mes">
                  {{ formatearHoras(grupo.total) }}
                </td>
              </tr>
            </tfoot>
          </table>
        </section>
      </template>
    </template>
  </section>
</template>
