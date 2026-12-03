<script setup lang="ts">
import { ArrowLeft } from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { listarConsumosPersona, listarCposPersona } from '@/api/personas'
import type { ConsumoPersona, CpoPersona } from '@/api/tipos'
import AvatarPersona from '@/componentes/compartido/AvatarPersona.vue'
import {
  CLASE_COLUMNA_FIJA,
  CLASE_FILA_CABECERA,
  CLASE_FILA_TOTAL,
  CLASE_NUMERO,
  CLASE_PILDORA_PENDIENTE,
  CLASE_SELECT,
  CLASE_SUPERFICIE,
  CLASE_TITULO_SECCION,
  CLASE_VACIO,
  claseFila,
  claseNumero,
} from '@/componentes/cpos/estilos'
import { Label } from '@/componentes/ui/label'
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/componentes/ui/table'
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

/**
 * Clase de una línea del detalle: la cebra va por meses (todas las líneas de un
 * mes con el mismo fondo) y solo la última línea del mes lleva la raya inferior.
 */
function claseLinea(indiceMes: number, ultima: boolean): string {
  return `${claseFila(indiceMes)} ${ultima ? '' : 'border-b-0'}`.trim()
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
      <div class="mt-2 flex items-center gap-3">
        <span aria-hidden="true" class="inline-flex"
          ><AvatarPersona :nombre="persona?.nombre ?? `Persona ${id}`"
        /></span>
        <div class="min-w-0">
          <p class="text-muted-foreground text-sm">Colaborador</p>
          <h2 class="text-xl font-semibold [overflow-wrap:anywhere]">
            {{ persona?.nombre ?? `Persona ${id}` }}
          </h2>
        </div>
      </div>

      <section class="mt-6 min-w-0" aria-labelledby="titulo-cpos-persona">
        <h3 id="titulo-cpos-persona" :class="CLASE_TITULO_SECCION">Lista de CPOs</h3>
        <p v-if="cpos.length === 0" :class="`${CLASE_VACIO} mt-2`">No está en ninguna CPO.</p>
        <div v-else :class="`${CLASE_SUPERFICIE} mt-3 max-w-full overflow-hidden`">
          <div class="relative w-full overflow-x-auto">
            <table
              class="w-full min-w-max caption-bottom text-sm"
              data-testid="cpos-persona"
              aria-label="Lista de CPOs"
            >
              <TableHeader class="bg-muted">
                <TableRow :class="CLASE_FILA_CABECERA">
                  <TableHead scope="col" :class="`bg-muted pl-3 ${CLASE_COLUMNA_FIJA}`"
                    >Código</TableHead
                  >
                  <TableHead scope="col">Descripción</TableHead>
                  <TableHead scope="col">Servicio</TableHead>
                  <TableHead scope="col" class="text-right">Horas</TableHead>
                  <TableHead scope="col" class="text-right">Tarifa</TableHead>
                  <TableHead scope="col" class="text-right">Importe</TableHead>
                  <TableHead scope="col" class="text-right">Facturado</TableHead>
                  <TableHead scope="col" class="text-right">Pendiente de facturar</TableHead>
                  <TableHead scope="col" class="text-right">Horas de la persona</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                <TableRow
                  v-for="(cpo, indice) in cpos"
                  :key="cpo.id"
                  data-cpo
                  :class="claseFila(indice)"
                >
                  <TableCell :class="`bg-inherit pl-3 font-mono font-medium ${CLASE_COLUMNA_FIJA}`">
                    <RouterLink :to="`/cpos/${cpo.id}`" class="hover:underline">{{
                      cpo.codigo
                    }}</RouterLink>
                  </TableCell>
                  <TableCell class="max-w-64 whitespace-normal [overflow-wrap:anywhere]">
                    {{ cpo.descripcion ?? '' }}
                  </TableCell>
                  <TableCell class="min-w-48 whitespace-normal [overflow-wrap:anywhere]">
                    <RouterLink :to="`/servicios/${cpo.servicio.id}`" class="hover:underline">{{
                      etiquetaServicio(cpo.servicio)
                    }}</RouterLink>
                  </TableCell>
                  <TableCell :class="CLASE_NUMERO">{{ formatearHoras(cpo.horas) }}</TableCell>
                  <TableCell :class="CLASE_NUMERO">{{ euros(cpo.tarifa) }}</TableCell>
                  <TableCell :class="CLASE_NUMERO">{{ euros(cpo.importe) }}</TableCell>
                  <TableCell :class="CLASE_NUMERO">{{ euros(cpo.facturado) }}</TableCell>
                  <TableCell
                    :class="
                      claseNumero(cpo.pendiente_facturar !== null && cpo.pendiente_facturar < 0)
                    "
                  >
                    {{ euros(cpo.pendiente_facturar) }}
                  </TableCell>
                  <TableCell :class="CLASE_NUMERO">{{
                    formatearHoras(cpo.horas_persona)
                  }}</TableCell>
                </TableRow>
              </TableBody>
            </table>
          </div>
        </div>
      </section>

      <section class="mt-8 min-w-0" aria-labelledby="titulo-detalle-persona">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 id="titulo-detalle-persona" :class="CLASE_TITULO_SECCION">Detalle de ejecución</h3>
          <div class="flex items-center gap-2">
            <Label for="anio-persona">Año</Label>
            <select id="anio-persona" v-model.number="anio" :class="`${CLASE_SELECT} w-28`">
              <option v-for="opcion in anios" :key="opcion" :value="opcion">{{ opcion }}</option>
            </select>
          </div>
        </div>
        <div :class="`${CLASE_SUPERFICIE} mt-3 max-w-full overflow-hidden`">
          <div class="relative w-full overflow-x-auto">
            <table
              class="w-full min-w-max caption-bottom text-sm"
              data-testid="detalle-persona"
              :aria-label="`Detalle de ejecución de ${anio}`"
            >
              <TableHeader class="bg-muted">
                <TableRow :class="CLASE_FILA_CABECERA">
                  <TableHead scope="col" :class="`bg-muted pl-3 ${CLASE_COLUMNA_FIJA}`"
                    >Mes {{ anio }}</TableHead
                  >
                  <TableHead scope="col" class="text-right">Horas mes</TableHead>
                  <TableHead scope="col">Código CPO</TableHead>
                  <TableHead scope="col" class="text-right">Horas CPO</TableHead>
                  <TableHead scope="col" class="text-right">H. incurridas</TableHead>
                  <TableHead scope="col" class="text-right">H. pendientes</TableHead>
                  <TableHead scope="col">Servicio</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                <template v-for="(fila, indiceMes) in detalle.filas" :key="fila.mes">
                  <TableRow
                    v-if="fila.lineas.length === 0"
                    :data-mes-persona="fila.mes"
                    :class="claseFila(indiceMes)"
                  >
                    <TableHead
                      scope="row"
                      :class="`bg-inherit pl-3 font-medium ${CLASE_COLUMNA_FIJA}`"
                      >{{ nombreMes(fila.mes) }}</TableHead
                    >
                    <TableCell />
                    <TableCell />
                    <TableCell />
                    <TableCell />
                    <TableCell />
                    <TableCell />
                  </TableRow>
                  <TableRow
                    v-for="(linea, indice) in fila.lineas"
                    v-else
                    :key="`${linea.pendiente ? 'p' : 'c'}-${linea.id}`"
                    :data-mes-persona="fila.mes"
                    data-linea
                    :class="claseLinea(indiceMes, indice === fila.lineas.length - 1)"
                  >
                    <TableHead
                      v-if="indice === 0"
                      scope="row"
                      :rowspan="fila.lineas.length"
                      :class="`bg-inherit pl-3 align-top font-medium ${CLASE_COLUMNA_FIJA}`"
                    >
                      {{ nombreMes(fila.mes) }}
                    </TableHead>
                    <TableCell
                      v-if="indice === 0"
                      :rowspan="fila.lineas.length"
                      :class="`${CLASE_NUMERO} align-top font-medium`"
                    >
                      {{ formatearHoras(fila.total) }}
                    </TableCell>
                    <TableCell class="font-mono">
                      <RouterLink
                        v-if="linea.cpo"
                        :to="`/cpos/${linea.cpo.id}`"
                        class="hover:underline"
                        >{{ linea.cpo.codigo }}</RouterLink
                      >
                      <span v-else :class="`${CLASE_PILDORA_PENDIENTE} font-sans`">Pdte CPO</span>
                    </TableCell>
                    <TableCell :class="CLASE_NUMERO">
                      {{ linea.cpo ? formatearHoras(linea.cpo.horas) : '' }}
                    </TableCell>
                    <TableCell :class="CLASE_NUMERO">{{ formatearHoras(linea.horas) }}</TableCell>
                    <TableCell
                      :class="
                        claseNumero(linea.cpo !== null && linea.cpo.horas_restantes_fin_mes < 0)
                      "
                    >
                      {{ linea.cpo ? formatearHoras(linea.cpo.horas_restantes_fin_mes) : '' }}
                    </TableCell>
                    <TableCell class="min-w-48 whitespace-normal [overflow-wrap:anywhere]">
                      <RouterLink :to="`/servicios/${linea.servicio.id}`" class="hover:underline">{{
                        etiquetaServicio(linea.servicio)
                      }}</RouterLink>
                    </TableCell>
                  </TableRow>
                </template>
              </TableBody>
              <tfoot>
                <TableRow :class="CLASE_FILA_TOTAL">
                  <TableHead
                    scope="row"
                    :class="`bg-muted pl-3 font-semibold ${CLASE_COLUMNA_FIJA}`"
                    >Total {{ anio }}</TableHead
                  >
                  <TableCell :class="CLASE_NUMERO" data-testid="total-anual">
                    {{ formatearHoras(detalle.total) }}
                  </TableCell>
                  <TableCell colspan="5" />
                </TableRow>
              </tfoot>
            </table>
          </div>
        </div>
      </section>
    </template>
  </section>
</template>
