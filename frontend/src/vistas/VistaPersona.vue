<script setup lang="ts">
import { ArrowLeft } from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { listarConsumosPersona, listarCposPersona } from '@/api/personas'
import type { ConsumoPersona, CpoPersona } from '@/api/tipos'
import AvatarPersona from '@/componentes/compartido/AvatarPersona.vue'
import TablaDatos, { type ColumnaTabla } from '@/componentes/compartido/TablaDatos.vue'
import {
  CLASE_COLUMNA_FIJA,
  CLASE_FILA_TOTAL,
  CLASE_NUMERO,
  CLASE_PILDORA_PENDIENTE,
  CLASE_SELECT,
  CLASE_TITULO_SECCION,
  CLASE_VACIO,
  claseNumero,
} from '@/componentes/cpos/estilos'
import { Label } from '@/componentes/ui/label'
import { TableCell, TableHead, TableRow } from '@/componentes/ui/table'
import {
  compararConNulosAlFinal,
  compararNumero,
  compararTexto,
} from '@/composables/useOrdenacionTabla'
import {
  aniosDisponibles,
  calcularDetallePersona,
  formatearEuros,
  formatearHoras,
  formatearMes,
  sumarHoras,
} from '@/lib/cpos'
import { useTiendaPersonas } from '@/stores/personas'
import { etiquetaServicio } from '@/stores/servicios'

// Página de una persona, como su pestaña de la Excel de control: arriba la
// «Lista de CPOs» en las que está (con importe, facturado, pendiente de
// facturar y sus horas) y debajo el «Detalle de ejecución» del año elegido: los
// 12 meses con las horas del mes y, por cada línea, la CPO (o «Pdte CPO» si las
// horas aún no tienen CPO), sus horas, las incurridas y las que le quedan a la
// CPO al final del mes. El nombre sale del catálogo de personas. Las dos
// tablas son la tabla común (buscador y orden por cada columna); en el detalle
// cada línea repite su mes, para que se lea igual al ordenar por otra columna,
// y el total del año suma las líneas visibles.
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

/** Primera columna, fija al desplazar en horizontal con el fondo de su fila. */
const CLASE_PRIMERA_COLUMNA = `bg-inherit ${CLASE_COLUMNA_FIJA}`

const COLUMNAS_CPOS: ColumnaTabla<CpoPersona>[] = [
  {
    clave: 'codigo',
    titulo: 'Código',
    ordenar: (a, b) => compararTexto(a.codigo, b.codigo),
    clase: `${CLASE_PRIMERA_COLUMNA} font-mono font-medium`,
  },
  {
    clave: 'descripcion',
    titulo: 'Descripción',
    ordenar: compararConNulosAlFinal((cpo) => cpo.descripcion || null, compararTexto),
    clase: 'max-w-64 [overflow-wrap:anywhere]',
  },
  {
    clave: 'servicio',
    titulo: 'Servicio',
    ordenar: (a, b) => compararTexto(etiquetaServicio(a.servicio), etiquetaServicio(b.servicio)),
    clase: 'min-w-48 [overflow-wrap:anywhere]',
  },
  {
    clave: 'horas',
    titulo: 'Horas',
    numerica: true,
    ordenar: (a, b) => compararNumero(a.horas, b.horas),
  },
  {
    clave: 'tarifa',
    titulo: 'Tarifa',
    numerica: true,
    ordenar: compararConNulosAlFinal((cpo) => cpo.tarifa, compararNumero),
  },
  {
    clave: 'importe',
    titulo: 'Importe',
    numerica: true,
    ordenar: compararConNulosAlFinal((cpo) => cpo.importe, compararNumero),
  },
  {
    clave: 'facturado',
    titulo: 'Facturado',
    numerica: true,
    ordenar: (a, b) => compararNumero(a.facturado, b.facturado),
  },
  {
    clave: 'pendiente_facturar',
    titulo: 'Pendiente de facturar',
    numerica: true,
    ordenar: compararConNulosAlFinal((cpo) => cpo.pendiente_facturar, compararNumero),
  },
  {
    clave: 'horas_persona',
    titulo: 'Horas de la persona',
    numerica: true,
    ordenar: (a, b) => compararNumero(a.horas_persona, b.horas_persona),
  },
]

/** Una fila del detalle: una línea de consumo, o un mes sin ninguna (`linea` nula). */
interface LineaDetalle {
  clave: string
  mes: string
  /** Horas de todo el mes; nulas en un mes sin líneas. */
  horasMes: number | null
  linea: ConsumoPersona | null
}

const lineasDetalle = computed<LineaDetalle[]>(() =>
  detalle.value.filas.flatMap((fila): LineaDetalle[] =>
    fila.lineas.length === 0
      ? [{ clave: fila.mes, mes: fila.mes, horasMes: null, linea: null }]
      : fila.lineas.map((linea) => ({
          clave: `${fila.mes}-${linea.pendiente ? 'p' : 'c'}-${linea.id}`,
          mes: fila.mes,
          horasMes: fila.total,
          linea,
        })),
  ),
)

function codigoLinea(fila: LineaDetalle): string | null {
  if (!fila.linea) return null
  return fila.linea.cpo?.codigo ?? 'Pdte CPO'
}

// El título de «Mes» lleva el año; los comparadores no dependen de él.
const columnasDetalle = computed<ColumnaTabla<LineaDetalle>[]>(() => [
  {
    clave: 'mes',
    titulo: `Mes ${anio.value}`,
    ordenar: (a, b) => a.mes.localeCompare(b.mes),
    clase: `${CLASE_PRIMERA_COLUMNA} font-medium`,
  },
  {
    clave: 'horasMes',
    titulo: 'Horas mes',
    numerica: true,
    ordenar: compararConNulosAlFinal((fila) => fila.horasMes, compararNumero),
  },
  {
    clave: 'codigo',
    titulo: 'Código CPO',
    ordenar: compararConNulosAlFinal(codigoLinea, compararTexto),
    clase: 'font-mono',
  },
  {
    clave: 'horasCpo',
    titulo: 'Horas CPO',
    numerica: true,
    ordenar: compararConNulosAlFinal((fila) => fila.linea?.cpo?.horas, compararNumero),
  },
  {
    clave: 'incurridas',
    titulo: 'H. incurridas',
    numerica: true,
    ordenar: compararConNulosAlFinal((fila) => fila.linea?.horas, compararNumero),
  },
  {
    clave: 'pendientes',
    titulo: 'H. pendientes',
    numerica: true,
    ordenar: compararConNulosAlFinal(
      (fila) => fila.linea?.cpo?.horas_restantes_fin_mes,
      compararNumero,
    ),
  },
  {
    clave: 'servicio',
    titulo: 'Servicio',
    ordenar: compararConNulosAlFinal(
      (fila) => (fila.linea ? etiquetaServicio(fila.linea.servicio) : null),
      compararTexto,
    ),
    clase: 'min-w-48 [overflow-wrap:anywhere]',
  },
])

function totalVisible(filas: LineaDetalle[]): number {
  return sumarHoras(filas.flatMap((fila) => (fila.linea ? [fila.linea] : [])))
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
  <section class="w-full min-w-0">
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
        <TablaDatos
          v-else
          class="mt-3"
          data-testid="cpos-persona"
          :filas="cpos"
          :columnas="COLUMNAS_CPOS"
          :clave-fila="(cpo) => cpo.id"
          :texto-busqueda="(cpo) => [cpo.codigo, cpo.descripcion, etiquetaServicio(cpo.servicio)]"
          etiqueta="Lista de CPOs"
          nombre-plural="CPOs"
          nombre-singular="CPO"
          :orden-inicial="{ clave: 'servicio', direccion: 'asc' }"
          :sin-resultados="(termino) => `Ninguna CPO coincide con «${termino}».`"
          :atributos-fila="() => ({ 'data-cpo': '' })"
        >
          <template #celda-codigo="{ fila }">
            <RouterLink :to="`/cpos/${fila.id}`" class="hover:underline">{{
              fila.codigo
            }}</RouterLink>
          </template>
          <template #celda-descripcion="{ fila }">{{ fila.descripcion ?? '' }}</template>
          <template #celda-servicio="{ fila }">
            <RouterLink :to="`/servicios/${fila.servicio.id}`" class="hover:underline">{{
              etiquetaServicio(fila.servicio)
            }}</RouterLink>
          </template>
          <template #celda-horas="{ fila }">{{ formatearHoras(fila.horas) }}</template>
          <template #celda-tarifa="{ fila }">{{ euros(fila.tarifa) }}</template>
          <template #celda-importe="{ fila }">{{ euros(fila.importe) }}</template>
          <template #celda-facturado="{ fila }">{{ euros(fila.facturado) }}</template>
          <template #celda-pendiente_facturar="{ fila }">
            <span
              :class="claseNumero(fila.pendiente_facturar !== null && fila.pendiente_facturar < 0)"
              >{{ euros(fila.pendiente_facturar) }}</span
            >
          </template>
          <template #celda-horas_persona="{ fila }">{{
            formatearHoras(fila.horas_persona)
          }}</template>
        </TablaDatos>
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
        <TablaDatos
          class="mt-3"
          data-testid="detalle-persona"
          :filas="lineasDetalle"
          :columnas="columnasDetalle"
          :clave-fila="(fila) => fila.clave"
          :texto-busqueda="
            (fila) => [
              nombreMes(fila.mes),
              codigoLinea(fila),
              fila.linea ? etiquetaServicio(fila.linea.servicio) : null,
            ]
          "
          :etiqueta="`Detalle de ejecución de ${anio}`"
          nombre-plural="líneas"
          nombre-singular="línea"
          :orden-inicial="{ clave: 'mes', direccion: 'asc' }"
          :sin-resultados="(termino) => `Ninguna línea coincide con «${termino}».`"
          :atributos-fila="
            (fila) => ({ 'data-mes-persona': fila.mes, 'data-linea': fila.linea ? '' : undefined })
          "
        >
          <template #celda-mes="{ fila }">{{ nombreMes(fila.mes) }}</template>
          <template #celda-horasMes="{ fila }">{{
            fila.horasMes === null ? '' : formatearHoras(fila.horasMes)
          }}</template>
          <!-- Las celdas sin dato quedan vacías (un slot vacío pintaría «—»). -->
          <template #celda-codigo="{ fila }">
            <RouterLink
              v-if="fila.linea?.cpo"
              :to="`/cpos/${fila.linea.cpo.id}`"
              class="hover:underline"
              >{{ fila.linea.cpo.codigo }}</RouterLink
            >
            <span v-else-if="fila.linea" :class="`${CLASE_PILDORA_PENDIENTE} font-sans`"
              >Pdte CPO</span
            >
            <template v-else>{{ '' }}</template>
          </template>
          <template #celda-horasCpo="{ fila }">{{
            fila.linea?.cpo ? formatearHoras(fila.linea.cpo.horas) : ''
          }}</template>
          <template #celda-incurridas="{ fila }">{{
            fila.linea ? formatearHoras(fila.linea.horas) : ''
          }}</template>
          <template #celda-pendientes="{ fila }">
            <span
              v-if="fila.linea?.cpo"
              :class="claseNumero(fila.linea.cpo.horas_restantes_fin_mes < 0)"
              >{{ formatearHoras(fila.linea.cpo.horas_restantes_fin_mes) }}</span
            >
            <template v-else>{{ '' }}</template>
          </template>
          <template #celda-servicio="{ fila }">
            <RouterLink
              v-if="fila.linea"
              :to="`/servicios/${fila.linea.servicio.id}`"
              class="hover:underline"
              >{{ etiquetaServicio(fila.linea.servicio) }}</RouterLink
            >
            <template v-else>{{ '' }}</template>
          </template>
          <template #pie="{ filas }">
            <TableRow :class="CLASE_FILA_TOTAL">
              <TableHead scope="row" :class="`bg-muted pl-3 font-semibold ${CLASE_COLUMNA_FIJA}`"
                >Total {{ anio }}</TableHead
              >
              <TableCell :class="CLASE_NUMERO" data-testid="total-anual">
                {{ formatearHoras(totalVisible(filas)) }}
              </TableCell>
              <TableCell colspan="5" />
            </TableRow>
          </template>
        </TablaDatos>
      </section>
    </template>
  </section>
</template>
