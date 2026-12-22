<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { obtenerCpo } from '@/api/cpos'
import type { ConsumoPendiente, CpoDetalle, CpoResumen } from '@/api/tipos'
import TablaDatos, { type ColumnaTabla } from '@/componentes/compartido/TablaDatos.vue'
import {
  CLASE_FILA_TOTAL,
  CLASE_NUMERO,
  CLASE_PILDORA_PENDIENTE,
  CLASE_TITULO_SECCION,
  CLASE_VACIO,
  claseNumero,
} from '@/componentes/cpos/estilos'
import { TableCell, TableRow } from '@/componentes/ui/table'
import {
  compararConNulosAlFinal,
  compararNumero,
  compararTexto,
} from '@/composables/useOrdenacionTabla'
import { formatearEuros, formatearHoras, formatearMes, sumarHoras } from '@/lib/cpos'
import {
  calcularVisionEconomica,
  type FilaCpoVision,
  type FilaMesVision,
} from '@/lib/visionEconomica'

// Sección «Visión económica» de la página de un servicio (la Excel «Visión
// global»): las CPOs con importe, facturado y pendiente, y el detalle de cada
// mes, en el que lo incurrido en una CPO se factura ese mes. Recibe las CPOs y
// las horas sin CPO que ya tiene la página y carga los consumos de cada CPO,
// otra vez cada vez que cambian. Las dos tablas son la tabla común (buscador y
// orden por cada columna) y sus totales suman las filas visibles.
const props = defineProps<{ cpos: CpoResumen[]; pendientes: ConsumoPendiente[] }>()

const detalles = ref<CpoDetalle[]>([])
const cargando = ref(true)
const error = ref<string | null>(null)

/** Lo que, si cambia en alguna CPO, cambia sus consumos o sus importes. */
const huellaCpos = computed(() =>
  props.cpos
    .map((c) => [c.id, c.horas, c.horas_consumidas, c.tarifa, c.facturado].join(':'))
    .join('|'),
)

let peticion = 0
watch(
  huellaCpos,
  async () => {
    const actual = ++peticion
    try {
      const cargados = await Promise.all(props.cpos.map((cpo) => obtenerCpo(cpo.id)))
      if (actual !== peticion) return
      detalles.value = cargados
      error.value = null
    } catch (motivo) {
      if (actual === peticion) error.value = (motivo as Error).message
    } finally {
      if (actual === peticion) cargando.value = false
    }
  },
  { immediate: true },
)

const vision = computed(() => calcularVisionEconomica(detalles.value, props.pendientes))

function euros(valor: number | null): string {
  return valor === null ? '—' : formatearEuros(valor)
}

function horas(valor: number | null): string {
  return valor === null ? '—' : formatearHoras(valor)
}

/** Suma redondeada a céntimos (los nulos cuentan como 0). */
function sumar(valores: readonly (number | null)[]): number {
  return sumarHoras(valores.map((valor) => ({ horas: valor ?? 0 })))
}

function descripcionCpo(cpo: FilaCpoVision): string {
  return `${cpo.descripcion ? `${cpo.descripcion} ` : ''}(${formatearHoras(cpo.horas)} horas)`
}

const COLUMNAS_CPOS: ColumnaTabla<FilaCpoVision>[] = [
  {
    clave: 'codigo',
    titulo: 'CPO',
    ordenar: (a, b) => compararTexto(a.codigo, b.codigo),
    clase: 'font-medium whitespace-nowrap',
  },
  {
    clave: 'descripcion',
    titulo: 'Descripción',
    ordenar: compararConNulosAlFinal((cpo) => cpo.descripcion || null, compararTexto),
    valor: descripcionCpo,
    clase: 'min-w-48 [overflow-wrap:anywhere]',
  },
  {
    clave: 'importe',
    titulo: 'Importe',
    numerica: true,
    ordenar: compararConNulosAlFinal((cpo) => cpo.importe, compararNumero),
    valor: (cpo) => euros(cpo.importe),
  },
  {
    clave: 'facturado',
    titulo: 'Facturado',
    numerica: true,
    ordenar: (a, b) => compararNumero(a.facturado, b.facturado),
    valor: (cpo) => euros(cpo.facturado),
  },
  {
    clave: 'pendiente',
    titulo: 'Pendiente de facturar',
    numerica: true,
    ordenar: compararConNulosAlFinal((cpo) => cpo.pendiente, compararNumero),
    clase: 'pr-3',
  },
]

const COLUMNAS_MESES: ColumnaTabla<FilaMesVision>[] = [
  {
    clave: 'mes',
    titulo: 'Mes',
    ordenar: (a, b) => a.mes.localeCompare(b.mes),
    valor: (fila) => formatearMes(fila.mes),
    clase: 'whitespace-nowrap',
  },
  {
    clave: 'codigoCpo',
    titulo: 'CPO',
    ordenar: compararConNulosAlFinal((fila) => fila.codigoCpo, compararTexto),
    clase: 'whitespace-nowrap',
  },
  {
    clave: 'horasCpo',
    titulo: 'Horas CPO',
    numerica: true,
    ordenar: compararConNulosAlFinal((fila) => fila.horasCpo, compararNumero),
    valor: (fila) => horas(fila.horasCpo),
  },
  {
    clave: 'incurridas',
    titulo: 'H. incurridas',
    numerica: true,
    ordenar: (a, b) => compararNumero(a.incurridas, b.incurridas),
    valor: (fila) => formatearHoras(fila.incurridas),
  },
  {
    clave: 'horasPendientesCpo',
    titulo: 'H. pendientes',
    ayuda: 'Horas que le quedan a la CPO al terminar el mes',
    numerica: true,
    ordenar: compararConNulosAlFinal((fila) => fila.horasPendientesCpo, compararNumero),
  },
  {
    clave: 'facturadoMes',
    titulo: 'Facturado mes',
    numerica: true,
    ordenar: compararConNulosAlFinal((fila) => fila.facturadoMes, compararNumero),
    valor: (fila) => euros(fila.facturadoMes),
  },
  {
    clave: 'facturadoAcumulado',
    titulo: 'Facturado acumulado',
    numerica: true,
    ordenar: compararConNulosAlFinal((fila) => fila.facturadoAcumulado, compararNumero),
    valor: (fila) => euros(fila.facturadoAcumulado),
  },
  {
    clave: 'pendienteFacturar',
    titulo: 'Pendiente de facturar',
    ayuda: 'Importe de la CPO menos su facturado acumulado',
    numerica: true,
    ordenar: compararConNulosAlFinal((fila) => fila.pendienteFacturar, compararNumero),
    clase: 'pr-3',
  },
]
</script>

<template>
  <section class="mt-8" aria-labelledby="titulo-vision-economica">
    <h3 id="titulo-vision-economica" :class="CLASE_TITULO_SECCION">Visión económica</h3>
    <p class="text-muted-foreground mt-1 text-sm">
      Lo incurrido en una CPO se factura ese mes (horas × tarifa); las horas sin CPO quedan
      pendientes de facturar.
    </p>

    <p v-if="error" class="text-destructive mt-3 text-sm" role="alert">{{ error }}</p>
    <p v-else-if="cargando" :class="`${CLASE_VACIO} mt-3`">Cargando…</p>
    <p
      v-else-if="vision.cpos.length === 0 && vision.meses.length === 0"
      :class="`${CLASE_VACIO} mt-3`"
    >
      Todavía no hay CPOs ni horas en este servicio.
    </p>
    <template v-else>
      <!-- Orden inicial como el de la API: CPOs por código; meses en orden
      cronológico y, dentro del mes, las CPOs por código y luego «Pdte CPO». -->
      <TablaDatos
        class="mt-3"
        data-testid="vision-cpos"
        :filas="vision.cpos"
        :columnas="COLUMNAS_CPOS"
        :clave-fila="(cpo) => cpo.id"
        :texto-busqueda="(cpo) => [cpo.codigo, cpo.descripcion]"
        etiqueta="CPOs del servicio: importes"
        nombre-plural="CPOs"
        nombre-singular="CPO"
        :orden-inicial="{ clave: 'codigo', direccion: 'asc' }"
        vacio="Todavía no hay CPOs en este servicio."
        :sin-resultados="(termino) => `Ninguna CPO coincide con «${termino}».`"
        :atributos-fila="() => ({ 'data-fila-cpo': '' })"
      >
        <template #celda-codigo="{ fila }">
          <RouterLink :to="`/cpos/${fila.id}`" class="hover:underline">{{
            fila.codigo
          }}</RouterLink>
        </template>
        <template #celda-pendiente="{ fila }">
          <span :class="claseNumero((fila.pendiente ?? 0) < 0)">{{ euros(fila.pendiente) }}</span>
        </template>
        <template #pie="{ filas }">
          <TableRow :class="CLASE_FILA_TOTAL">
            <TableCell class="pl-3">Total</TableCell>
            <TableCell />
            <TableCell :class="CLASE_NUMERO">{{
              euros(sumar(filas.map((cpo) => cpo.importe)))
            }}</TableCell>
            <TableCell :class="CLASE_NUMERO">{{
              euros(sumar(filas.map((cpo) => cpo.facturado)))
            }}</TableCell>
            <TableCell :class="claseNumero(sumar(filas.map((cpo) => cpo.pendiente)) < 0, 'pr-3')">{{
              euros(sumar(filas.map((cpo) => cpo.pendiente)))
            }}</TableCell>
          </TableRow>
        </template>
      </TablaDatos>

      <TablaDatos
        class="mt-4"
        data-testid="vision-meses"
        :filas="vision.meses"
        :columnas="COLUMNAS_MESES"
        :clave-fila="(fila) => `${fila.mes}-${fila.idCpo ?? 'pendiente'}`"
        :texto-busqueda="(fila) => [formatearMes(fila.mes), fila.codigoCpo ?? 'Pdte CPO']"
        etiqueta="Detalle mensual"
        nombre-plural="líneas"
        nombre-singular="línea"
        :orden-inicial="{ clave: 'mes', direccion: 'asc' }"
        vacio="Todavía no hay horas en este servicio."
        :sin-resultados="(termino) => `Ninguna línea coincide con «${termino}».`"
        :atributos-fila="() => ({ 'data-fila-mes': '' })"
      >
        <template #celda-codigoCpo="{ fila }">
          <span v-if="fila.codigoCpo === null" :class="CLASE_PILDORA_PENDIENTE">Pdte CPO</span>
          <template v-else>{{ fila.codigoCpo }}</template>
        </template>
        <template #celda-horasPendientesCpo="{ fila }">
          <span :class="claseNumero((fila.horasPendientesCpo ?? 0) < 0)">{{
            horas(fila.horasPendientesCpo)
          }}</span>
        </template>
        <template #celda-pendienteFacturar="{ fila }">
          <span :class="claseNumero((fila.pendienteFacturar ?? 0) < 0)">{{
            euros(fila.pendienteFacturar)
          }}</span>
        </template>
        <template #pie="{ filas }">
          <TableRow :class="CLASE_FILA_TOTAL">
            <TableCell class="pl-3">Total</TableCell>
            <TableCell />
            <TableCell />
            <TableCell :class="CLASE_NUMERO">{{
              formatearHoras(sumar(filas.map((fila) => fila.incurridas)))
            }}</TableCell>
            <TableCell />
            <TableCell :class="CLASE_NUMERO">{{
              euros(sumar(filas.map((fila) => fila.facturadoMes)))
            }}</TableCell>
            <TableCell />
            <TableCell class="pr-3" />
          </TableRow>
        </template>
      </TablaDatos>
      <p
        v-if="vision.totalesMeses.horasSinCpo > 0"
        class="text-muted-foreground mt-2 text-sm"
        data-testid="horas-sin-cpo"
      >
        {{ formatearHoras(vision.totalesMeses.horasSinCpo) }} horas sin CPO pendientes de facturar.
      </p>
    </template>
  </section>
</template>
