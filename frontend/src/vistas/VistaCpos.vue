<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { listarCpos } from '@/api/cpos'
import type { CpoResumen } from '@/api/tipos'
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
  <section class="max-w-5xl">
    <h2 class="text-xl font-semibold">CPOs</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Bolsas de horas de los servicios. Se crean y editan desde la página de cada servicio.
    </p>

    <p v-if="error" class="text-destructive mt-4 text-sm" role="alert">{{ error }}</p>
    <p v-else-if="!cargando && cpos.length === 0" class="text-muted-foreground mt-6 text-sm">
      Todavía no hay CPOs.
    </p>
    <div v-else-if="cpos.length > 0" class="bg-background mt-6 overflow-x-auto rounded-md border">
      <table class="w-full text-sm" aria-label="CPOs">
        <thead class="text-muted-foreground text-left">
          <tr>
            <th scope="col" class="p-2 font-medium">Código</th>
            <th scope="col" class="p-2 font-medium">Servicio</th>
            <th scope="col" class="p-2 text-right font-medium">Horas</th>
            <th scope="col" class="p-2 text-right font-medium">Consumidas</th>
            <th scope="col" class="p-2 text-right font-medium">Restantes</th>
            <th scope="col" class="p-2 text-right font-medium">Importe</th>
            <th scope="col" class="p-2 text-right font-medium">Facturado</th>
            <th scope="col" class="p-2 text-right font-medium">Pendiente de facturar</th>
            <th scope="col" class="p-2 font-medium"><span class="sr-only">Estado</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="cpo in cpos" :key="cpo.id" data-cpo class="border-t">
            <td class="p-2 font-mono">
              <RouterLink :to="`/cpos/${cpo.id}`" class="hover:underline">{{
                cpo.codigo
              }}</RouterLink>
            </td>
            <td class="p-2 [overflow-wrap:anywhere]">
              <RouterLink :to="`/servicios/${cpo.servicio.id}`" class="hover:underline">{{
                etiquetaServicio(cpo.servicio)
              }}</RouterLink>
            </td>
            <td class="p-2 text-right tabular-nums">{{ formatearHoras(cpo.horas) }}</td>
            <td class="p-2 text-right tabular-nums">{{ formatearHoras(cpo.horas_consumidas) }}</td>
            <td
              class="p-2 text-right tabular-nums"
              :class="{ 'text-destructive font-medium': cpo.excedida }"
            >
              {{ formatearHoras(cpo.horas_restantes) }}
            </td>
            <td class="p-2 text-right whitespace-nowrap tabular-nums">{{ euros(cpo.importe) }}</td>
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
            <td class="p-2">
              <span
                v-if="cpo.excedida"
                data-testid="excedida"
                class="bg-destructive/10 text-destructive rounded-full px-2 py-0.5 text-xs font-semibold"
                >Excedida</span
              >
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
