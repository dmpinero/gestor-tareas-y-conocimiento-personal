<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import { obtenerCpo } from '@/api/cpos'
import type { ConsumoPendiente, CpoDetalle, CpoResumen } from '@/api/tipos'
import {
  CLASE_FILA_CABECERA,
  CLASE_FILA_TOTAL,
  CLASE_NUMERO,
  CLASE_PILDORA_PENDIENTE,
  CLASE_SUPERFICIE,
  CLASE_TITULO_SECCION,
  CLASE_VACIO,
  claseFila,
  claseNumero,
} from '@/componentes/cpos/estilos'
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/componentes/ui/table'
import { formatearEuros, formatearHoras, formatearMes } from '@/lib/cpos'
import { calcularVisionEconomica } from '@/lib/visionEconomica'

// Sección «Visión económica» de la página de un servicio (la Excel «Visión
// global»): las CPOs con importe, facturado y pendiente, y el detalle de cada
// mes, en el que lo incurrido en una CPO se factura ese mes. Recibe las CPOs y
// las horas sin CPO que ya tiene la página y carga los consumos de cada CPO,
// otra vez cada vez que cambian.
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
      <div :class="`${CLASE_SUPERFICIE} mt-3 overflow-hidden`">
        <div class="relative w-full overflow-x-auto">
          <table class="w-full caption-bottom text-sm" aria-label="CPOs del servicio: importes">
            <TableHeader class="bg-muted">
              <TableRow :class="CLASE_FILA_CABECERA">
                <TableHead scope="col" class="pl-3">CPO</TableHead>
                <TableHead scope="col">Descripción</TableHead>
                <TableHead scope="col" class="text-right">Importe</TableHead>
                <TableHead scope="col" class="text-right">Facturado</TableHead>
                <TableHead scope="col" class="pr-3 text-right">Pendiente de facturar</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow
                v-for="(cpo, indice) in vision.cpos"
                :key="cpo.id"
                data-fila-cpo
                :class="claseFila(indice)"
              >
                <TableCell class="pl-3 font-medium whitespace-nowrap">
                  <RouterLink :to="`/cpos/${cpo.id}`" class="hover:underline">{{
                    cpo.codigo
                  }}</RouterLink>
                </TableCell>
                <TableCell class="min-w-48 whitespace-normal [overflow-wrap:anywhere]"
                  >{{ cpo.descripcion ? `${cpo.descripcion} ` : '' }}({{
                    formatearHoras(cpo.horas)
                  }}
                  horas)</TableCell
                >
                <TableCell :class="CLASE_NUMERO">{{ euros(cpo.importe) }}</TableCell>
                <TableCell :class="CLASE_NUMERO">{{ euros(cpo.facturado) }}</TableCell>
                <TableCell :class="claseNumero((cpo.pendiente ?? 0) < 0, 'pr-3')">{{
                  euros(cpo.pendiente)
                }}</TableCell>
              </TableRow>
              <TableRow :class="CLASE_FILA_TOTAL">
                <TableCell class="pl-3">Total</TableCell>
                <TableCell />
                <TableCell :class="CLASE_NUMERO">{{ euros(vision.totalesCpos.importe) }}</TableCell>
                <TableCell :class="CLASE_NUMERO">{{
                  euros(vision.totalesCpos.facturado)
                }}</TableCell>
                <TableCell :class="claseNumero(vision.totalesCpos.pendiente < 0, 'pr-3')">{{
                  euros(vision.totalesCpos.pendiente)
                }}</TableCell>
              </TableRow>
            </TableBody>
          </table>
        </div>
      </div>

      <div :class="`${CLASE_SUPERFICIE} mt-4 overflow-hidden`">
        <div class="relative w-full overflow-x-auto">
          <table class="w-full caption-bottom text-sm" aria-label="Detalle mensual">
            <TableHeader class="bg-muted">
              <TableRow :class="CLASE_FILA_CABECERA">
                <TableHead scope="col" class="pl-3">Mes</TableHead>
                <TableHead scope="col">CPO</TableHead>
                <TableHead scope="col" class="text-right">Horas CPO</TableHead>
                <TableHead scope="col" class="text-right">H. incurridas</TableHead>
                <TableHead
                  scope="col"
                  class="text-right"
                  title="Horas que le quedan a la CPO al terminar el mes"
                  >H. pendientes</TableHead
                >
                <TableHead scope="col" class="text-right">Facturado mes</TableHead>
                <TableHead scope="col" class="text-right">Facturado acumulado</TableHead>
                <TableHead
                  scope="col"
                  class="pr-3 text-right"
                  title="Importe de la CPO menos su facturado acumulado"
                  >Pendiente de facturar</TableHead
                >
              </TableRow>
            </TableHeader>
            <TableBody>
              <TableRow
                v-for="(fila, indice) in vision.meses"
                :key="`${fila.mes}-${fila.idCpo ?? 'pendiente'}`"
                data-fila-mes
                :class="claseFila(indice)"
              >
                <TableCell class="pl-3 whitespace-nowrap">{{ formatearMes(fila.mes) }}</TableCell>
                <TableCell class="whitespace-nowrap">
                  <span v-if="fila.codigoCpo === null" :class="CLASE_PILDORA_PENDIENTE"
                    >Pdte CPO</span
                  >
                  <template v-else>{{ fila.codigoCpo }}</template>
                </TableCell>
                <TableCell :class="CLASE_NUMERO">{{ horas(fila.horasCpo) }}</TableCell>
                <TableCell :class="CLASE_NUMERO">{{ formatearHoras(fila.incurridas) }}</TableCell>
                <TableCell :class="claseNumero((fila.horasPendientesCpo ?? 0) < 0)">{{
                  horas(fila.horasPendientesCpo)
                }}</TableCell>
                <TableCell :class="CLASE_NUMERO">{{ euros(fila.facturadoMes) }}</TableCell>
                <TableCell :class="CLASE_NUMERO">{{ euros(fila.facturadoAcumulado) }}</TableCell>
                <TableCell :class="claseNumero((fila.pendienteFacturar ?? 0) < 0, 'pr-3')">{{
                  euros(fila.pendienteFacturar)
                }}</TableCell>
              </TableRow>
              <TableRow :class="CLASE_FILA_TOTAL">
                <TableCell class="pl-3">Total</TableCell>
                <TableCell />
                <TableCell />
                <TableCell :class="CLASE_NUMERO">{{
                  formatearHoras(vision.totalesMeses.incurridas)
                }}</TableCell>
                <TableCell />
                <TableCell :class="CLASE_NUMERO">{{
                  euros(vision.totalesMeses.facturado)
                }}</TableCell>
                <TableCell />
                <TableCell class="pr-3" />
              </TableRow>
            </TableBody>
          </table>
        </div>
      </div>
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
