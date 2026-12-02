<script setup lang="ts">
import { ArrowLeft } from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { listarConsumosPersona, listarCposPersona } from '@/api/personas'
import type { ConsumoPersona, CpoPersona } from '@/api/tipos'
import {
  aniosDisponibles,
  calcularDetallePersona,
  formatearEuros,
  formatearHoras,
  formatearMes,
} from '@/lib/cpos'
import { useTiendaPersonas } from '@/stores/personas'
import { etiquetaServicio } from '@/stores/servicios'

// Página de una persona, como su pestaña de la Excel de control: arriba la
// «Lista de CPOs» en las que está (con importe, facturado, pendiente de
// facturar y sus horas) y debajo el «Detalle de ejecución» del año elegido: los
// 12 meses con las horas del mes y, por cada línea, la CPO (o «Pdte CPO» si las
// horas aún no tienen CPO), sus horas, las incurridas y las que le quedan a la
// CPO al final del mes. El nombre sale del catálogo de personas.
const props = defineProps<{ id: string }>()

const tienda = useTiendaPersonas()
const idPersona = computed(() => (/^\d+$/.test(props.id) ? Number(props.id) : null))
const persona = computed(() => tienda.personas.find((p) => p.id === idPersona.value) ?? null)

type Estado = 'cargando' | 'listo' | 'no-encontrada' | 'error'
const estado = ref<Estado>('cargando')
const errorCarga = ref<string | null>(null)
const consumos = ref<ConsumoPersona[]>([])
const cpos = ref<CpoPersona[]>([])

const anioActual = new Date().getFullYear()
const anio = ref(anioActual)
const anios = computed(() =>
  aniosDisponibles(
    consumos.value.map((c) => c.mes),
    anioActual,
  ),
)
const detalle = computed(() => calcularDetallePersona(consumos.value, anio.value))

function euros(valor: number | null): string {
  return valor === null ? '—' : formatearEuros(valor)
}

function nombreMes(mes: string): string {
  return formatearMes(mes).split(' de ')[0] ?? mes
}

watch(
  idPersona,
  async (id) => {
    anio.value = anioActual
    if (id === null) {
      estado.value = 'no-encontrada'
      return
    }
    estado.value = 'cargando'
    try {
      const [lista, listaCpos] = await Promise.all([
        listarConsumosPersona(id),
        listarCposPersona(id),
        tienda.cargar(),
      ])
      if (id !== idPersona.value) return
      consumos.value = lista
      cpos.value = listaCpos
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
  <section class="max-w-6xl min-w-0">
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
      <p class="text-muted-foreground mt-2 text-sm">Colaborador</p>
      <h2 class="text-xl font-semibold [overflow-wrap:anywhere]">
        {{ persona?.nombre ?? `Persona ${id}` }}
      </h2>

      <section class="mt-6 min-w-0" aria-labelledby="titulo-cpos-persona">
        <h3 id="titulo-cpos-persona" class="text-lg font-semibold">Lista de CPOs</h3>
        <p v-if="cpos.length === 0" class="text-muted-foreground mt-2 text-sm">
          No está en ninguna CPO.
        </p>
        <div v-else class="bg-background mt-3 max-w-full overflow-x-auto rounded-md border">
          <table
            class="w-full min-w-max text-sm"
            data-testid="cpos-persona"
            aria-label="Lista de CPOs"
          >
            <thead class="text-muted-foreground bg-muted/40 text-left">
              <tr>
                <th scope="col" class="p-2 font-medium">Código</th>
                <th scope="col" class="p-2 font-medium">Descripción</th>
                <th scope="col" class="p-2 font-medium">Servicio</th>
                <th scope="col" class="p-2 text-right font-medium">Horas</th>
                <th scope="col" class="p-2 text-right font-medium">Tarifa</th>
                <th scope="col" class="p-2 text-right font-medium">Importe</th>
                <th scope="col" class="p-2 text-right font-medium">Facturado</th>
                <th scope="col" class="p-2 text-right font-medium">Pendiente de facturar</th>
                <th scope="col" class="p-2 text-right font-medium">Horas de la persona</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="cpo in cpos" :key="cpo.id" data-cpo class="border-t">
                <td class="p-2 font-mono">
                  <RouterLink :to="`/cpos/${cpo.id}`" class="hover:underline">{{
                    cpo.codigo
                  }}</RouterLink>
                </td>
                <td class="max-w-64 p-2 [overflow-wrap:anywhere] whitespace-normal">
                  {{ cpo.descripcion ?? '' }}
                </td>
                <td class="p-2">
                  <RouterLink :to="`/servicios/${cpo.servicio.id}`" class="hover:underline">{{
                    etiquetaServicio(cpo.servicio)
                  }}</RouterLink>
                </td>
                <td class="p-2 text-right tabular-nums">{{ formatearHoras(cpo.horas) }}</td>
                <td class="p-2 text-right whitespace-nowrap tabular-nums">
                  {{ euros(cpo.tarifa) }}
                </td>
                <td class="p-2 text-right whitespace-nowrap tabular-nums">
                  {{ euros(cpo.importe) }}
                </td>
                <td class="p-2 text-right whitespace-nowrap tabular-nums">
                  {{ euros(cpo.facturado) }}
                </td>
                <td
                  class="p-2 text-right whitespace-nowrap tabular-nums"
                  :class="{
                    'text-destructive font-medium':
                      cpo.pendiente_facturar !== null && cpo.pendiente_facturar < 0,
                  }"
                >
                  {{ euros(cpo.pendiente_facturar) }}
                </td>
                <td class="p-2 text-right tabular-nums">{{ formatearHoras(cpo.horas_persona) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="mt-8 min-w-0" aria-labelledby="titulo-detalle-persona">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 id="titulo-detalle-persona" class="text-lg font-semibold">Detalle de ejecución</h3>
          <label for="anio-persona" class="flex items-center gap-2 text-sm">
            Año
            <select
              id="anio-persona"
              v-model.number="anio"
              class="border-input dark:bg-input/30 focus-visible:border-ring focus-visible:ring-ring/50 h-9 rounded-md border bg-transparent px-3 text-sm shadow-xs outline-none focus-visible:ring-[3px]"
            >
              <option v-for="opcion in anios" :key="opcion" :value="opcion">{{ opcion }}</option>
            </select>
          </label>
        </div>
        <div class="bg-background mt-3 max-w-full overflow-x-auto rounded-md border">
          <table
            class="w-full min-w-max text-sm"
            data-testid="detalle-persona"
            :aria-label="`Detalle de ejecución de ${anio}`"
          >
            <thead class="text-muted-foreground bg-muted/40 text-left">
              <tr>
                <th scope="col" class="p-2 font-medium">Mes {{ anio }}</th>
                <th scope="col" class="p-2 text-right font-medium">Horas mes</th>
                <th scope="col" class="p-2 font-medium">Código CPO</th>
                <th scope="col" class="p-2 text-right font-medium">Horas CPO</th>
                <th scope="col" class="p-2 text-right font-medium">H. incurridas</th>
                <th scope="col" class="p-2 text-right font-medium">H. pendientes</th>
                <th scope="col" class="p-2 font-medium">Servicio</th>
              </tr>
            </thead>
            <tbody>
              <template v-for="fila in detalle.filas" :key="fila.mes">
                <tr v-if="fila.lineas.length === 0" :data-mes-persona="fila.mes" class="border-t">
                  <th scope="row" class="p-2 text-left font-medium">{{ nombreMes(fila.mes) }}</th>
                  <td class="p-2" />
                  <td class="p-2" />
                  <td class="p-2" />
                  <td class="p-2" />
                  <td class="p-2" />
                  <td class="p-2" />
                </tr>
                <tr
                  v-for="(linea, indice) in fila.lineas"
                  v-else
                  :key="`${linea.pendiente ? 'p' : 'c'}-${linea.id}`"
                  :data-mes-persona="fila.mes"
                  data-linea
                  :class="{ 'border-t': indice === 0 }"
                >
                  <th
                    v-if="indice === 0"
                    scope="row"
                    :rowspan="fila.lineas.length"
                    class="p-2 text-left align-top font-medium"
                  >
                    {{ nombreMes(fila.mes) }}
                  </th>
                  <td
                    v-if="indice === 0"
                    :rowspan="fila.lineas.length"
                    class="p-2 text-right align-top font-medium tabular-nums"
                  >
                    {{ formatearHoras(fila.total) }}
                  </td>
                  <td class="p-2 font-mono">
                    <RouterLink
                      v-if="linea.cpo"
                      :to="`/cpos/${linea.cpo.id}`"
                      class="hover:underline"
                      >{{ linea.cpo.codigo }}</RouterLink
                    >
                    <span v-else class="font-sans font-medium text-amber-700 dark:text-amber-400"
                      >Pdte CPO</span
                    >
                  </td>
                  <td class="p-2 text-right tabular-nums">
                    {{ linea.cpo ? formatearHoras(linea.cpo.horas) : '' }}
                  </td>
                  <td class="p-2 text-right tabular-nums">{{ formatearHoras(linea.horas) }}</td>
                  <td
                    class="p-2 text-right tabular-nums"
                    :class="{
                      'text-destructive font-medium':
                        linea.cpo !== null && linea.cpo.horas_restantes_fin_mes < 0,
                    }"
                  >
                    {{ linea.cpo ? formatearHoras(linea.cpo.horas_restantes_fin_mes) : '' }}
                  </td>
                  <td class="p-2">
                    <RouterLink :to="`/servicios/${linea.servicio.id}`" class="hover:underline">{{
                      etiquetaServicio(linea.servicio)
                    }}</RouterLink>
                  </td>
                </tr>
              </template>
            </tbody>
            <tfoot>
              <tr class="border-t font-semibold">
                <th scope="row" class="p-2 text-left">Total {{ anio }}</th>
                <td class="p-2 text-right tabular-nums" data-testid="total-anual">
                  {{ formatearHoras(detalle.total) }}
                </td>
                <td colspan="5" />
              </tr>
            </tfoot>
          </table>
        </div>
      </section>
    </template>
  </section>
</template>
