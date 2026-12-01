<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'

import type { Persona } from '@/api/tipos'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { validarCpo, type ErroresCpo } from '@/lib/cpos'

// Alta o edición de una CPO. Solo ofrece las personas del servicio (la API
// rechaza las demás). Valida antes de emitir `guardar`; el fallo de la API llega
// por `error` y se muestra dentro del formulario.
const props = defineProps<{
  idBase: string
  etiqueta: string
  textoGuardar: string
  personasDisponibles: Persona[]
  inicial?: { codigo: string; horas: number; personas: number[] }
  guardando?: boolean
  error?: string | null
}>()

const emit = defineEmits<{
  guardar: [datos: { codigo: string; horas: number; personas: number[] }]
  cancelar: []
}>()

const codigo = ref(props.inicial?.codigo ?? '')
const horas = ref<string | number | null>(props.inicial ? String(props.inicial.horas) : '')
const personas = ref<number[]>([...(props.inicial?.personas ?? [])])
const errores = ref<ErroresCpo>({})

onMounted(async () => {
  await nextTick()
  document.getElementById(`${props.idBase}-codigo`)?.focus()
})

function guardar(): void {
  const validacion = validarCpo({
    codigo: codigo.value,
    horas: horas.value,
    personas: personas.value,
  })
  errores.value = 'errores' in validacion ? validacion.errores : {}
  if ('datos' in validacion) emit('guardar', validacion.datos)
}
</script>

<template>
  <form
    :aria-label="etiqueta"
    class="bg-background grid gap-3 rounded-md border p-4"
    novalidate
    @submit.prevent="guardar"
  >
    <div class="grid gap-3 sm:grid-cols-2">
      <div class="grid min-w-0 gap-1.5">
        <Label :for="`${idBase}-codigo`">Código</Label>
        <Input
          :id="`${idBase}-codigo`"
          v-model="codigo"
          required
          autocomplete="off"
          :aria-invalid="errores.codigo ? true : undefined"
          @keydown.esc="emit('cancelar')"
        />
        <p v-if="errores.codigo" class="text-destructive text-sm" role="alert">
          {{ errores.codigo }}
        </p>
      </div>
      <div class="grid min-w-0 gap-1.5">
        <Label :for="`${idBase}-horas`">Horas</Label>
        <Input
          :id="`${idBase}-horas`"
          v-model="horas"
          inputmode="decimal"
          autocomplete="off"
          required
          :aria-invalid="errores.horas ? true : undefined"
          @keydown.esc="emit('cancelar')"
        />
        <p v-if="errores.horas" class="text-destructive text-sm" role="alert">
          {{ errores.horas }}
        </p>
      </div>
    </div>
    <fieldset class="grid gap-1.5">
      <legend class="mb-1.5 text-sm font-medium">Personas</legend>
      <p v-if="personasDisponibles.length === 0" class="text-muted-foreground text-sm">
        Asocia antes alguna persona al servicio.
      </p>
      <div v-else class="flex flex-wrap gap-x-4 gap-y-2">
        <label
          v-for="persona in personasDisponibles"
          :key="persona.id"
          :for="`${idBase}-persona-${persona.id}`"
          class="flex items-center gap-2 text-sm"
        >
          <input
            :id="`${idBase}-persona-${persona.id}`"
            v-model="personas"
            type="checkbox"
            class="accent-primary size-4"
            :value="persona.id"
          />
          {{ persona.nombre }}
        </label>
      </div>
      <p v-if="errores.personas" class="text-destructive text-sm" role="alert">
        {{ errores.personas }}
      </p>
    </fieldset>
    <p v-if="error" class="text-destructive text-sm" role="alert">{{ error }}</p>
    <div class="flex gap-2">
      <Button type="submit" :disabled="guardando">{{ textoGuardar }}</Button>
      <Button type="button" variant="outline" @click="emit('cancelar')">Cancelar</Button>
    </div>
  </form>
</template>
