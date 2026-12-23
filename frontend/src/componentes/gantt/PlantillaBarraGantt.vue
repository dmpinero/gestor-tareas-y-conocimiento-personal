<script setup lang="ts">
import type { ITask } from '@svar-ui/vue-gantt'
import { computed } from 'vue'

// Contenido de una barra del Gantt con el % de avance (prop `taskTemplate` de
// SVAR). Reproduce el contenido por defecto de SVAR (el nombre dentro de la
// barra; en los hitos, fuera) y añade el avance redondeado tras el nombre. Si
// la etiqueta no cabe en la barra (barras cortas o el zoom alejado de la
// captura), va a su derecha, como el nombre de los hitos, para que el avance
// siempre se vea. SVAR también pasa `api` y `onaction`, que aquí no se usan.
const props = defineProps<{
  data: ITask & { $w?: number }
  api?: unknown
  onaction?: unknown
}>()

const avance = computed(() => `${Math.round(props.data.progress ?? 0)}%`)

// Ancho aproximado de la etiqueta: se mide con la fuente de las barras cuando
// hay canvas; si no, unos 7 px por carácter. Más el relleno de la barra.
const RELLENO_BARRA = 16
let medidor: CanvasRenderingContext2D | null | undefined

function anchoTexto(texto: string): number {
  if (medidor === undefined) {
    medidor = document.createElement('canvas').getContext?.('2d') ?? null
    if (medidor) medidor.font = '600 13px system-ui, sans-serif'
  }
  return medidor ? medidor.measureText(texto).width : texto.length * 7
}

const fuera = computed(() => {
  const ancho = props.data.$w
  if (ancho === undefined) return false
  return anchoTexto(`${props.data.text ?? ''} · ${avance.value}`) + RELLENO_BARRA > ancho
})
</script>

<template>
  <div v-if="props.data.type === 'milestone'" class="wx-text-out">{{ props.data.text }}</div>
  <div v-else-if="fuera" class="wx-text-out etiqueta-fuera">
    {{ props.data.text }} · <span data-avance class="font-semibold">{{ avance }}</span>
  </div>
  <div v-else class="wx-content">
    {{ props.data.text }} · <span data-avance class="font-semibold">{{ avance }}</span>
  </div>
</template>

<style scoped>
/* A la derecha de la barra y centrada en su alto, como el nombre de los hitos
   (SVAR solo coloca así `.wx-text-out` en los hitos). */
.etiqueta-fuera {
  left: 100%;
  top: 50%;
  transform: translateY(-50%);
  padding-left: 6px;
  white-space: nowrap;
}
</style>
