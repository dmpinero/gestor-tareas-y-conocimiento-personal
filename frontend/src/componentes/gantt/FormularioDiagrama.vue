<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'

import type { DatosDiagramaGantt } from '@/api/tipos'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { Textarea } from '@/componentes/ui/textarea'
import { validarDiagrama, type ErroresDiagrama } from '@/lib/gantt'

// Alta o edición del nombre y la descripción de un diagrama de Gantt, con el
// aspecto del formulario de una tarea. Valida antes de emitir `guardar`; el
// fallo de la API llega por `error` y se muestra en el pie.
const props = defineProps<{
  idBase: string
  etiqueta: string
  textoGuardar: string
  inicial?: DatosDiagramaGantt
  guardando?: boolean
  error?: string | null
}>()

const emit = defineEmits<{
  guardar: [datos: DatosDiagramaGantt]
  cancelar: []
}>()

// Sin `maxlength`: así se ve el mensaje del límite en vez de cortar lo pegado.
const nombre = ref(props.inicial?.nombre ?? '')
const descripcion = ref<string | null>(props.inicial?.descripcion ?? '')
const errores = ref<ErroresDiagrama>({})

onMounted(async () => {
  await nextTick()
  document.getElementById(`${props.idBase}-nombre`)?.focus()
})

function guardar(): void {
  const validacion = validarDiagrama({ nombre: nombre.value, descripcion: descripcion.value })
  errores.value = 'errores' in validacion ? validacion.errores : {}
  if ('datos' in validacion) emit('guardar', validacion.datos)
}
</script>

<template>
  <form
    :aria-label="etiqueta"
    class="flex flex-col overflow-hidden"
    novalidate
    @submit.prevent="guardar"
  >
    <div class="flex flex-col gap-3 px-4 pb-4">
      <p class="text-muted-foreground text-xs">
        Los campos con * (borde rojo) son obligatorios; los de borde verde, opcionales.
      </p>
      <div class="campo-obligatorio flex min-w-0 flex-col gap-1.5">
        <span class="flex items-center gap-0.5">
          <Label :for="`${idBase}-nombre`">Nombre</Label
          ><span aria-hidden="true" class="text-destructive text-sm leading-none">*</span>
        </span>
        <Input
          :id="`${idBase}-nombre`"
          v-model="nombre"
          required
          autocomplete="off"
          :aria-invalid="errores.nombre ? true : undefined"
        />
        <p v-if="errores.nombre" class="text-destructive text-sm" role="alert">
          {{ errores.nombre }}
        </p>
      </div>
      <div class="campo-opcional flex min-w-0 flex-col gap-1.5">
        <Label :for="`${idBase}-descripcion`">Descripción</Label>
        <Textarea
          :id="`${idBase}-descripcion`"
          v-model="descripcion"
          :aria-invalid="errores.descripcion ? true : undefined"
        />
        <p v-if="errores.descripcion" class="text-destructive text-sm" role="alert">
          {{ errores.descripcion }}
        </p>
      </div>
    </div>
    <div class="bg-background flex flex-col gap-2 border-t px-4 py-3">
      <p v-if="error" class="text-destructive text-sm" role="alert">{{ error }}</p>
      <div class="flex gap-2">
        <Button type="submit" variant="success" :disabled="guardando">{{ textoGuardar }}</Button>
        <Button type="button" variant="destructive" @click="emit('cancelar')">Cancelar</Button>
      </div>
    </div>
  </form>
</template>

<style scoped>
/* Los mismos bordes que el formulario de una tarea: rojo en los obligatorios y
   verde en los opcionales (contraste de al menos 3:1, WCAG 1.4.11). */
.campo-obligatorio :deep(:is(input, textarea)) {
  border-color: oklch(0.577 0.245 27.325); /* rojo 600 */
}
.campo-opcional :deep(:is(input, textarea)) {
  border-color: oklch(0.527 0.154 150.069); /* verde 700 */
}
:global(.dark) .campo-obligatorio :deep(:is(input, textarea)) {
  border-color: oklch(0.704 0.191 22.216); /* rojo 400 */
}
:global(.dark) .campo-opcional :deep(:is(input, textarea)) {
  border-color: oklch(0.792 0.209 151.711); /* verde 400 */
}
</style>
