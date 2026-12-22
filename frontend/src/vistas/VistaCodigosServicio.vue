<script setup lang="ts">
import { ArrowLeft, Pencil, Plus, Trash2 } from '@lucide/vue'
import { computed, nextTick, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import type { CodigoServicio } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import TablaDatos, { type ColumnaTabla } from '@/componentes/compartido/TablaDatos.vue'
import { Button } from '@/componentes/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/componentes/ui/dialog'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { compararTexto } from '@/composables/useOrdenacionTabla'
import { validarCodigoServicio } from '@/lib/codigosServicio'
import { useTiendaCodigosServicio } from '@/stores/codigosServicio'

// Catálogo de códigos de servicio de Ajustes (como el de subestados), en la tabla
// común, con alta y renombrado en una modal. Se eligen al dar de alta una
// oportunidad AXAS MS3, donde también se pueden crear.
const ID_BOTON_NUEVO = 'boton-nuevo-codigo-servicio'
const ID_CAMPO = 'nombre-codigo-servicio-nuevo'

const tienda = useTiendaCodigosServicio()

onMounted(() => {
  void tienda.cargar()
})

const COLUMNAS: ColumnaTabla<CodigoServicio>[] = [
  { clave: 'nombre', titulo: 'Código', ordenar: (a, b) => compararTexto(a.nombre, b.nombre) },
]

// --- Alta y renombrado, en una modal --------------------------------------------
// Sin `maxlength` en el campo: así se ve el mensaje del límite en vez de cortar
// lo que se pega.
const formularioAbierto = ref(false)
const aRenombrar = ref<CodigoServicio | null>(null)
const nombre = ref('')
const errorFormulario = ref<string | null>(null)
const guardando = ref(false)

const etiquetaFormulario = computed(() =>
  aRenombrar.value
    ? `Renombrar código de servicio ${aRenombrar.value.nombre}`
    : 'Añadir código de servicio',
)

async function abrirFormulario(codigo: CodigoServicio | null): Promise<void> {
  aRenombrar.value = codigo
  nombre.value = codigo?.nombre ?? ''
  errorFormulario.value = null
  formularioAbierto.value = true
  await nextTick()
  document.getElementById(ID_CAMPO)?.focus()
}

function cerrarFormulario(): void {
  if (guardando.value) return
  formularioAbierto.value = false
}

async function guardar(): Promise<void> {
  const validacion = validarCodigoServicio(nombre.value)
  errorFormulario.value = 'error' in validacion ? validacion.error : null
  if ('error' in validacion) return
  guardando.value = true
  const correcto = aRenombrar.value
    ? await tienda.renombrar(aRenombrar.value.id, validacion.nombre)
    : Boolean(await tienda.crear(validacion.nombre))
  guardando.value = false
  if (correcto) formularioAbierto.value = false
  else errorFormulario.value = tienda.error
}

// --- Eliminar, con confirmación ----------------------------------------------
// El botón que abrió la confirmación desaparece al borrar: el foco va a «Nuevo
// código» en vez de perderse en el <body>.
const aEliminar = ref<CodigoServicio | null>(null)
const procesando = ref(false)
const errorDialogo = ref<string | null>(null)
let devolverFoco = false

function pedirEliminar(codigo: CodigoServicio): void {
  errorDialogo.value = null
  aEliminar.value = codigo
}

function alCambiarConfirmacion(abierta: boolean): void {
  if (abierta || procesando.value) return
  aEliminar.value = null
}

async function confirmarEliminar(): Promise<void> {
  const codigo = aEliminar.value
  if (!codigo || procesando.value) return
  procesando.value = true
  const correcto = await tienda.eliminar(codigo.id)
  procesando.value = false
  if (!correcto) {
    errorDialogo.value = tienda.error
    return
  }
  devolverFoco = true
  aEliminar.value = null
}

function alDevolverFoco(evento: Event): void {
  if (!devolverFoco) return
  evento.preventDefault()
  document.getElementById(ID_BOTON_NUEVO)?.focus()
  devolverFoco = false
}
</script>

<template>
  <section class="w-full min-w-0">
    <RouterLink
      to="/ajustes"
      class="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />
      Volver a Ajustes
    </RouterLink>
    <h2 class="mt-2 text-xl font-semibold">Códigos de servicio</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Se eligen al dar de alta una oportunidad AXAS MS3, que usa sus 2 últimos caracteres. También
      se crean al escribir uno nuevo en ese formulario.
    </p>

    <p
      v-if="tienda.error && !formularioAbierto && aEliminar === null"
      class="text-destructive mt-2 text-sm"
      role="alert"
    >
      {{ tienda.error }}
    </p>

    <TablaDatos
      class="mt-4"
      :filas="tienda.codigos"
      :columnas="COLUMNAS"
      :clave-fila="(codigo) => codigo.id"
      :texto-busqueda="(codigo) => [codigo.nombre]"
      etiqueta="Códigos de servicio"
      nombre-plural="códigos de servicio"
      nombre-singular="código de servicio"
      :orden-inicial="{ clave: 'nombre', direccion: 'asc' }"
      :cargando="tienda.cargando"
      vacio="Todavía no hay códigos de servicio."
      :sin-resultados="(termino) => `Ningún código de servicio coincide con «${termino}».`"
      :atributos-fila="() => ({ 'data-codigo-servicio': '' })"
    >
      <template #barra>
        <Button :id="ID_BOTON_NUEVO" type="button" variant="success" @click="abrirFormulario(null)">
          <Plus aria-hidden="true" />Nuevo código
        </Button>
      </template>
      <template #celda-nombre="{ fila }">
        <span
          data-testid="nombre-codigo-servicio"
          class="font-mono text-sm [overflow-wrap:anywhere]"
          >{{ fila.nombre }}</span
        >
      </template>
      <template #acciones="{ fila }">
        <Button
          type="button"
          size="icon"
          variant="ghost"
          class="size-8"
          :aria-label="`Renombrar código de servicio ${fila.nombre}`"
          :title="`Renombrar código de servicio ${fila.nombre}`"
          @click="abrirFormulario(fila)"
        >
          <Pencil aria-hidden="true" />
        </Button>
        <Button
          type="button"
          size="icon"
          variant="ghost"
          class="text-destructive size-8"
          :aria-label="`Eliminar código de servicio ${fila.nombre}`"
          :title="`Eliminar código de servicio ${fila.nombre}`"
          @click="pedirEliminar(fila)"
        >
          <Trash2 aria-hidden="true" />
        </Button>
      </template>
    </TablaDatos>

    <Dialog :open="formularioAbierto" @update:open="(abierto) => !abierto && cerrarFormulario()">
      <DialogContent sin-aspa class="flex max-w-lg flex-col gap-0 overflow-hidden p-0">
        <DialogHeader class="p-4">
          <DialogTitle>{{
            aRenombrar ? 'Renombrar código de servicio' : 'Nuevo código de servicio'
          }}</DialogTitle>
          <DialogDescription class="sr-only">Nombre del código de servicio.</DialogDescription>
        </DialogHeader>
        <form
          :aria-label="etiquetaFormulario"
          class="flex flex-col gap-4 px-4 pb-4"
          novalidate
          @submit.prevent="guardar"
        >
          <div class="flex flex-col gap-1.5">
            <Label :for="ID_CAMPO">Código de servicio</Label>
            <Input
              :id="ID_CAMPO"
              v-model="nombre"
              required
              autocomplete="off"
              placeholder="AXAS0024"
              :aria-label="
                aRenombrar ? `Nuevo nombre del código de servicio ${aRenombrar.nombre}` : undefined
              "
              :aria-invalid="errorFormulario ? true : undefined"
            />
            <p v-if="errorFormulario" class="text-destructive text-sm" role="alert">
              {{ errorFormulario }}
            </p>
          </div>
          <div class="flex justify-end gap-2">
            <Button type="button" variant="outline" @click="cerrarFormulario">Cancelar</Button>
            <Button type="submit" variant="success" :disabled="guardando">{{
              aRenombrar ? 'Guardar' : 'Añadir código'
            }}</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>

    <DialogoConfirmacion
      :abierto="aEliminar !== null"
      :titulo="`¿Eliminar el código de servicio ${aEliminar?.nombre ?? ''}?`"
      descripcion="Dejará de aparecer al dar de alta oportunidades AXAS MS3."
      texto-confirmar="Eliminar"
      :procesando="procesando"
      :error="errorDialogo"
      @update:abierto="alCambiarConfirmacion"
      @confirmar="confirmarEliminar"
      @cierre-foco="alDevolverFoco"
    />
  </section>
</template>
