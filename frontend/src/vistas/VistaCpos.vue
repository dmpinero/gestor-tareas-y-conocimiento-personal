<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { listarCpos } from '@/api/cpos'
import type { CpoResumen } from '@/api/tipos'
import TablaDatos, { type ColumnaTabla } from '@/componentes/compartido/TablaDatos.vue'
import { CLASE_COLUMNA_FIJA, CLASE_PILDORA_EXCEDIDA, claseNumero } from '@/componentes/cpos/estilos'
import {
  compararConNulosAlFinal,
  compararNumero,
  compararTexto,
} from '@/composables/useOrdenacionTabla'
import { formatearEuros, formatearHoras } from '@/lib/cpos'
import { etiquetaServicio } from '@/stores/servicios'

// Sección «CPOs»: el histórico de todas las CPOs, por servicio y código, con sus
// horas, las consumidas, las restantes (negativas si se excedió), los datos
// económicos (importe, facturado y pendiente de facturar; «—» sin tarifa) y la
// marca de excedida, en la tabla común con buscador y orden por cada columna.
// Se crean desde la página de cada servicio.
const cpos = ref<CpoResumen[]>([])
const cargando = ref(true)
const error = ref<string | null>(null)

function euros(valor: number | null): string {
  return valor === null ? '—' : formatearEuros(valor)
}

const COLUMNAS: ColumnaTabla<CpoResumen>[] = [
  {
    clave: 'codigo',
    titulo: 'Código',
    ordenar: (a, b) => compararTexto(a.codigo, b.codigo),
    clase: `bg-inherit font-mono font-medium ${CLASE_COLUMNA_FIJA}`,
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
    valor: (cpo) => formatearHoras(cpo.horas),
  },
  {
    clave: 'consumidas',
    titulo: 'Consumidas',
    numerica: true,
    ordenar: (a, b) => compararNumero(a.horas_consumidas, b.horas_consumidas),
    valor: (cpo) => formatearHoras(cpo.horas_consumidas),
  },
  {
    clave: 'restantes',
    titulo: 'Restantes',
    numerica: true,
    ordenar: (a, b) => compararNumero(a.horas_restantes, b.horas_restantes),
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
    ordenar: compararConNulosAlFinal((cpo) => cpo.pendiente_facturar, compararNumero),
  },
  {
    clave: 'estado',
    titulo: 'Estado',
    ordenar: (a, b) => compararNumero(Number(a.excedida), Number(b.excedida)),
  },
]

function textoBusqueda(cpo: CpoResumen): string[] {
  return [cpo.codigo, etiquetaServicio(cpo.servicio), cpo.excedida ? 'Excedida' : '']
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
  <section class="w-full min-w-0">
    <h2 class="text-xl font-semibold">CPOs</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Bolsas de horas de los servicios. Se crean y editan desde la página de cada servicio.
    </p>

    <p v-if="error" class="text-destructive mt-4 text-sm" role="alert">{{ error }}</p>
    <TablaDatos
      v-else
      class="mt-4"
      data-testid="superficie-cpos"
      :filas="cpos"
      :columnas="COLUMNAS"
      :clave-fila="(cpo) => cpo.id"
      :texto-busqueda="textoBusqueda"
      etiqueta="CPOs"
      nombre-plural="CPOs"
      nombre-singular="CPO"
      :orden-inicial="{ clave: 'servicio', direccion: 'asc' }"
      :cargando="cargando"
      vacio="Todavía no hay CPOs."
      :sin-resultados="(termino) => `Ninguna CPO coincide con «${termino}».`"
      :atributos-fila="() => ({ 'data-cpo': '' })"
    >
      <template #celda-codigo="{ fila }">
        <RouterLink :to="`/cpos/${fila.id}`" class="hover:underline">{{ fila.codigo }}</RouterLink>
      </template>
      <template #celda-servicio="{ fila }">
        <RouterLink :to="`/servicios/${fila.servicio.id}`" class="hover:underline">{{
          etiquetaServicio(fila.servicio)
        }}</RouterLink>
      </template>
      <template #celda-restantes="{ fila }">
        <span :class="claseNumero(fila.excedida)">{{ formatearHoras(fila.horas_restantes) }}</span>
      </template>
      <template #celda-pendiente="{ fila }">
        <span
          :class="claseNumero(fila.pendiente_facturar !== null && fila.pendiente_facturar < 0)"
          >{{ euros(fila.pendiente_facturar) }}</span
        >
      </template>
      <template #celda-estado="{ fila }">
        <span v-if="fila.excedida" data-testid="excedida" :class="CLASE_PILDORA_EXCEDIDA"
          >Excedida</span
        >
        <!-- Vacía (no «—»): una CPO sin exceder no lleva marca. -->
        <span v-else />
      </template>
    </TablaDatos>
  </section>
</template>
