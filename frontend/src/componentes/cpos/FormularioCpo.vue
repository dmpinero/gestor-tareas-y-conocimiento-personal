<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'

import type { Persona } from '@/api/tipos'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { Textarea } from '@/componentes/ui/textarea'
import { validarCpo, type DatosFormularioCpo, type ErroresCpo } from '@/lib/cpos'

// Alta o edición de una CPO, con sus datos económicos (tarifa €/h, facturado y
// los textos libres). Solo ofrece las personas del servicio (la API rechaza las
// demás). Emite siempre el cuerpo completo: el PUT es reemplazo completo. Valida antes de emitir `guardar`; el fallo de la API llega
// por `error` y se muestra dentro del formulario.
const props = defineProps<{
  idBase: string
  etiqueta: string
  textoGuardar: string
  personasDisponibles: Persona[]
  inicial?: {
    codigo: string
    horas: number
    personas: number[]
    descripcion?: string | null
    tarifa?: number | null
    facturado?: number
    observaciones?: string | null
  }
  guardando?: boolean
  error?: string | null
}>()

const emit = defineEmits<{
  guardar: [datos: DatosFormularioCpo]
  cancelar: []
}>()

const codigo = ref(props.inicial?.codigo ?? '')
const horas = ref<string | number | null>(props.inicial ? String(props.inicial.horas) : '')
const personas = ref<number[]>([...(props.inicial?.personas ?? [])])
const descripcion = ref(props.inicial?.descripcion ?? '')
const tarifa = ref<string | number | null>(textoNumero(props.inicial?.tarifa))
const facturado = ref<string | number | null>(textoNumero(props.inicial?.facturado))
const observaciones = ref<string | null>(props.inicial?.observaciones ?? '')

/** Número con coma decimal para editarlo; vacío si no hay (o es 0). */
function textoNumero(valor: number | null | undefined): string {
  return valor ? String(valor).replace('.', ',') : ''
}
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
    descripcion: descripcion.value,
    tarifa: tarifa.value,
    facturado: facturado.value,
    observaciones: observaciones.value,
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
    <div class="grid min-w-0 gap-1.5">
      <Label :for="`${idBase}-descripcion`">Descripción</Label>
      <Input
        :id="`${idBase}-descripcion`"
        v-model="descripcion"
        autocomplete="off"
        :aria-invalid="errores.descripcion ? true : undefined"
        @keydown.esc="emit('cancelar')"
      />
      <p v-if="errores.descripcion" class="text-destructive text-sm" role="alert">
        {{ errores.descripcion }}
      </p>
    </div>
    <div class="grid gap-3 sm:grid-cols-2">
      <div class="grid min-w-0 gap-1.5">
        <Label :for="`${idBase}-tarifa`">Tarifa (€/h)</Label>
        <Input
          :id="`${idBase}-tarifa`"
          v-model="tarifa"
          inputmode="decimal"
          autocomplete="off"
          placeholder="Sin tarifa"
          :aria-invalid="errores.tarifa ? true : undefined"
          @keydown.esc="emit('cancelar')"
        />
        <p v-if="errores.tarifa" class="text-destructive text-sm" role="alert">
          {{ errores.tarifa }}
        </p>
      </div>
      <div class="grid min-w-0 gap-1.5">
        <Label :for="`${idBase}-facturado`">Facturado (€)</Label>
        <Input
          :id="`${idBase}-facturado`"
          v-model="facturado"
          inputmode="decimal"
          autocomplete="off"
          placeholder="0"
          :aria-invalid="errores.facturado ? true : undefined"
          @keydown.esc="emit('cancelar')"
        />
        <p v-if="errores.facturado" class="text-destructive text-sm" role="alert">
          {{ errores.facturado }}
        </p>
      </div>
    </div>
    <div class="grid min-w-0 gap-1.5">
      <Label :for="`${idBase}-observaciones`">Observaciones</Label>
      <Textarea
        :id="`${idBase}-observaciones`"
        v-model="observaciones"
        :aria-invalid="errores.observaciones ? true : undefined"
      />
      <p v-if="errores.observaciones" class="text-destructive text-sm" role="alert">
        {{ errores.observaciones }}
      </p>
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
