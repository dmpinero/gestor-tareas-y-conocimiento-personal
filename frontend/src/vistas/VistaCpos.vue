<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { listarCpos } from '@/api/cpos'
import type { CpoResumen } from '@/api/tipos'
import {
  CLASE_COLUMNA_FIJA,
  CLASE_FILA_CABECERA,
  CLASE_NUMERO,
  CLASE_PILDORA_EXCEDIDA,
  CLASE_SUPERFICIE,
  CLASE_VACIO,
  claseFila,
  claseNumero,
} from '@/componentes/cpos/estilos'
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/componentes/ui/table'
import { formatearEuros, formatearHoras } from '@/lib/cpos'
import { etiquetaServicio } from '@/stores/servicios'

// Sección «CPOs»: el histórico de todas las CPOs, por servicio y código, con sus
// horas, las consumidas, las restantes (negativas si se excedió), los datos
// económicos (importe, facturado y pendiente de facturar; «—» sin tarifa) y la
// marca de excedida. Se crean desde la página de cada servicio.
const cpos = ref<CpoResumen[]>([])
const cargando = ref(true)
const error = ref<string | null>(null)

function euros(valor: number | null): string {
  return valor === null ? '—' : formatearEuros(valor)
}

onMounted(async () => {
  try {
    cpos.value = await listarCpos()
  } catch (motivo) {
    error.value = (motivo as Error).message
  } finally {
    cargando.value = false
  }
})
</script>

<template>
  <section class="max-w-6xl min-w-0">
    <h2 class="text-xl font-semibold">CPOs</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Bolsas de horas de los servicios. Se crean y editan desde la página de cada servicio.
    </p>

    <p v-if="error" class="text-destructive mt-4 text-sm" role="alert">{{ error }}</p>
    <p v-else-if="!cargando && cpos.length === 0" :class="`${CLASE_VACIO} mt-4`">
      Todavía no hay CPOs.
    </p>
    <!-- La tabla va en su propia superficie, como la de «Mi trabajo». -->
    <div
      v-else-if="cpos.length > 0"
      :class="`${CLASE_SUPERFICIE} mt-4 overflow-hidden`"
      data-testid="superficie-cpos"
    >
      <div class="relative w-full overflow-x-auto">
        <table class="w-full caption-bottom text-sm" aria-label="CPOs">
          <TableHeader class="bg-muted">
            <TableRow :class="CLASE_FILA_CABECERA">
              <TableHead scope="col" :class="`bg-muted pl-3 ${CLASE_COLUMNA_FIJA}`"
                >Código</TableHead
              >
              <TableHead scope="col">Servicio</TableHead>
              <TableHead scope="col" class="text-right">Horas</TableHead>
              <TableHead scope="col" class="text-right">Consumidas</TableHead>
              <TableHead scope="col" class="text-right">Restantes</TableHead>
              <TableHead scope="col" class="text-right">Importe</TableHead>
              <TableHead scope="col" class="text-right">Facturado</TableHead>
              <TableHead scope="col" class="text-right">Pendiente de facturar</TableHead>
              <TableHead scope="col"><span class="sr-only">Estado</span></TableHead>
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
              <TableCell class="min-w-48 whitespace-normal [overflow-wrap:anywhere]">
                <RouterLink :to="`/servicios/${cpo.servicio.id}`" class="hover:underline">{{
                  etiquetaServicio(cpo.servicio)
                }}</RouterLink>
              </TableCell>
              <TableCell :class="CLASE_NUMERO">{{ formatearHoras(cpo.horas) }}</TableCell>
              <TableCell :class="CLASE_NUMERO">{{
                formatearHoras(cpo.horas_consumidas)
              }}</TableCell>
              <TableCell :class="claseNumero(cpo.excedida)">
                {{ formatearHoras(cpo.horas_restantes) }}
              </TableCell>
              <TableCell :class="CLASE_NUMERO">{{ euros(cpo.importe) }}</TableCell>
              <TableCell :class="CLASE_NUMERO">{{ euros(cpo.facturado) }}</TableCell>
              <TableCell
                :class="claseNumero(cpo.pendiente_facturar !== null && cpo.pendiente_facturar < 0)"
              >
                {{ euros(cpo.pendiente_facturar) }}
              </TableCell>
              <TableCell>
                <span v-if="cpo.excedida" data-testid="excedida" :class="CLASE_PILDORA_EXCEDIDA"
                  >Excedida</span
                >
              </TableCell>
            </TableRow>
          </TableBody>
        </table>
      </div>
    </div>
  </section>
</template>
