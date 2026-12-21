<script setup lang="ts">
import type { ITask } from '@svar-ui/vue-gantt'
import { computed } from 'vue'

// Contenido de una barra del Gantt con el % de avance (prop `taskTemplate` de
// SVAR). Reproduce el contenido por defecto de SVAR (el nombre dentro de la
// barra; en los hitos, fuera) y añade el avance redondeado tras el nombre. SVAR
// también pasa `api` y `onaction`, que aquí no se usan.
const props = defineProps<{
  data: ITask
  api?: unknown
  onaction?: unknown
}>()

const avance = computed(() => `${Math.round(props.data.progress ?? 0)}%`)
</script>

<template>
  <div v-if="props.data.type === 'milestone'" class="wx-text-out">{{ props.data.text }}</div>
  <div v-else class="wx-content">
    {{ props.data.text }} · <span data-avance class="font-semibold">{{ avance }}</span>
  </div>
</template>
