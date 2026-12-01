<script setup lang="ts">
import { computed } from 'vue'

import type { CpoResumen } from '@/api/tipos'
import { formatearHoras, porcentajeConsumido } from '@/lib/cpos'

// Barra de consumo de una CPO: la parte rellena son las horas consumidas. Una
// CPO excedida (más consumo que horas) se pinta en rojo, con la marca
// «Excedida» y las restantes en negativo.
const props = defineProps<{
  cpo: Pick<CpoResumen, 'codigo' | 'horas' | 'horas_consumidas' | 'horas_restantes' | 'excedida'>
}>()

const porcentaje = computed(() => porcentajeConsumido(props.cpo.horas, props.cpo.horas_consumidas))
</script>

<template>
  <div class="grid gap-1.5">
    <div
      role="progressbar"
      :aria-label="`Consumo de la CPO ${cpo.codigo}`"
      aria-valuemin="0"
      :aria-valuemax="cpo.horas"
      :aria-valuenow="Math.min(cpo.horas_consumidas, cpo.horas)"
      :aria-valuetext="`${formatearHoras(cpo.horas_consumidas)} de ${formatearHoras(cpo.horas)} horas`"
      class="bg-muted h-2.5 w-full overflow-hidden rounded-full"
    >
      <div
        class="h-full rounded-full transition-[width]"
        :class="cpo.excedida ? 'bg-destructive' : 'bg-emerald-500'"
        :style="{ width: `${porcentaje}%` }"
      />
    </div>
    <p
      class="text-muted-foreground flex flex-wrap items-center gap-x-3 gap-y-1 text-xs"
      data-testid="resumen-consumo"
    >
      <span>Consumidas: {{ formatearHoras(cpo.horas_consumidas) }} h</span>
      <span :class="{ 'text-destructive font-medium': cpo.excedida }">
        Restantes: {{ formatearHoras(cpo.horas_restantes) }} h
      </span>
      <span>de {{ formatearHoras(cpo.horas) }} h</span>
      <span
        v-if="cpo.excedida"
        data-testid="excedida"
        class="bg-destructive/10 text-destructive rounded-full px-2 py-0.5 font-semibold"
        >Excedida</span
      >
    </p>
  </div>
</template>
