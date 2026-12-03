<script setup lang="ts">
import { nextTick, onMounted, ref } from 'vue'

import type { Persona } from '@/api/tipos'
import { CLASE_SUPERFICIE } from '@/componentes/cpos/estilos'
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
  <!-- Mismo aspecto que el formulario de una tarea: leyenda de obligatorios,
       borde rojo en los obligatorios y verde en los opcionales, y pie con
       «Guardar» en verde y «Cancelar» en rojo. -->
  <form
    :aria-label="etiqueta"
    :class="`${CLASE_SUPERFICIE} flex flex-col overflow-hidden`"
    novalidate
    @submit.prevent="guardar"
  >
    <div class="flex flex-col gap-3 p-4">
      <p data-testid="leyenda-campos" class="text-muted-foreground text-xs">
        Los campos con * (borde rojo) son obligatorios; los de borde verde, opcionales.
      </p>
      <div class="grid gap-3 sm:grid-cols-2">
        <div class="campo-obligatorio flex min-w-0 flex-col gap-1.5">
          <span class="flex items-center gap-0.5">
            <Label :for="`${idBase}-codigo`">Código</Label
            ><span aria-hidden="true" class="text-destructive text-sm leading-none">*</span>
          </span>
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
        <div class="campo-obligatorio flex min-w-0 flex-col gap-1.5">
          <span class="flex items-center gap-0.5">
            <Label :for="`${idBase}-horas`">Horas</Label
            ><span aria-hidden="true" class="text-destructive text-sm leading-none">*</span>
          </span>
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
      <div class="campo-opcional flex min-w-0 flex-col gap-1.5">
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
        <div class="campo-opcional flex min-w-0 flex-col gap-1.5">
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
        <div class="campo-opcional flex min-w-0 flex-col gap-1.5">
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
      <div class="campo-opcional flex min-w-0 flex-col gap-1.5">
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
      <fieldset class="flex min-w-0 flex-col gap-1.5">
        <legend class="mb-1.5 text-sm leading-none font-medium">
          Personas<span aria-hidden="true" class="text-destructive">*</span>
        </legend>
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
/* Los mismos bordes que el formulario de una tarea (FormularioTarea): rojo en
   los campos obligatorios y verde en los opcionales, con un contraste de al
   menos 3:1 con el fondo (WCAG 1.4.11). */
.campo-obligatorio :deep(:is(input, textarea, select)) {
  border-color: oklch(0.577 0.245 27.325); /* rojo 600 */
}
.campo-opcional :deep(:is(input, textarea, select)) {
  border-color: oklch(0.527 0.154 150.069); /* verde 700 */
}
:global(.dark) .campo-obligatorio :deep(:is(input, textarea, select)) {
  border-color: oklch(0.704 0.191 22.216); /* rojo 400 */
}
:global(.dark) .campo-opcional :deep(:is(input, textarea, select)) {
  border-color: oklch(0.792 0.209 151.711); /* verde 400 */
}
</style>
