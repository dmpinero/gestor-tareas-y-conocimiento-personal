<script setup lang="ts">
import type { CpoResumen } from '@/api/tipos'
import { formatearEuros } from '@/lib/cpos'

// Línea con los datos económicos de una CPO: tarifa, importe (horas × tarifa),
// facturado y pendiente de facturar (en rojo si es negativo). Sin tarifa no hay
// importe ni pendiente y se muestran como «—».
defineProps<{
  cpo: Pick<CpoResumen, 'tarifa' | 'importe' | 'facturado' | 'pendiente_facturar'>
}>()

function euros(valor: number | null): string {
  return valor === null ? '—' : formatearEuros(valor)
}
</script>

<template>
  <p
    class="text-muted-foreground flex flex-wrap items-center gap-x-3 gap-y-1 text-xs tabular-nums"
    data-testid="economico"
  >
    <span>Tarifa: {{ cpo.tarifa === null ? 'sin tarifa' : `${euros(cpo.tarifa)}/h` }}</span>
    <span>Importe: {{ euros(cpo.importe) }}</span>
    <span>Facturado: {{ euros(cpo.facturado) }}</span>
    <span
      data-testid="pendiente-facturar"
      :class="{
        'text-destructive font-medium':
          cpo.pendiente_facturar !== null && cpo.pendiente_facturar < 0,
      }"
      >Pendiente de facturar: {{ euros(cpo.pendiente_facturar) }}</span
    >
  </p>
</template>
