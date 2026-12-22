<script setup lang="ts">
import { Plus, Server } from '@lucide/vue'
import { nextTick, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import type { Servicio } from '@/api/tipos'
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
import { useTiendaServicios, validarServicio, type ErroresServicio } from '@/stores/servicios'

// Sección «Servicios»: los servicios (cada uno enlazado a su página) en la tabla
// común, con el alta en una modal. La tienda es la misma que usa la barra
// lateral, así que el servicio creado aparece también allí sin recargar.
const ID_CLIENTE = 'cliente-servicio-nuevo'

const tienda = useTiendaServicios()

onMounted(() => {
  void tienda.cargar()
})

// Ordenar por una columna desempata por la otra, como la lista de la tienda.
const COLUMNAS: ColumnaTabla<Servicio>[] = [
  {
    clave: 'cliente',
    titulo: 'Cliente',
    ordenar: (a, b) => compararTexto(a.cliente, b.cliente) || compararTexto(a.nombre, b.nombre),
  },
  {
    clave: 'nombre',
    titulo: 'Servicio',
    ordenar: (a, b) => compararTexto(a.nombre, b.nombre) || compararTexto(a.cliente, b.cliente),
  },
]

// --- Alta, en una modal ---------------------------------------------------------
// Sin `maxlength` en los campos: así se ve el mensaje del límite en vez de
// cortar lo que se pega.
const formularioAbierto = ref(false)
const cliente = ref('')
const nombre = ref('')
const errores = ref<ErroresServicio>({})
const errorFormulario = ref<string | null>(null)
const guardando = ref(false)

async function abrirFormulario(): Promise<void> {
  cliente.value = ''
  nombre.value = ''
  errores.value = {}
  errorFormulario.value = null
  formularioAbierto.value = true
  await nextTick()
  document.getElementById(ID_CLIENTE)?.focus()
}

function cerrarFormulario(): void {
  if (guardando.value) return
  formularioAbierto.value = false
}

async function crear(): Promise<void> {
  const validacion = validarServicio({ cliente: cliente.value, nombre: nombre.value })
  errores.value = 'errores' in validacion ? validacion.errores : {}
  errorFormulario.value = null
  if ('errores' in validacion) return
  guardando.value = true
  const creado = await tienda.crear(validacion.datos)
  guardando.value = false
  if (creado) formularioAbierto.value = false
  else errorFormulario.value = tienda.error
}
</script>

<template>
  <section class="w-full min-w-0">
    <h2 class="text-xl font-semibold">Servicios</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Cada servicio tiene su propia página y aparece bajo «Servicios» en el menú lateral.
    </p>

    <p v-if="tienda.error && !formularioAbierto" class="text-destructive mt-2 text-sm" role="alert">
      {{ tienda.error }}
    </p>

    <TablaDatos
      class="mt-4"
      :filas="tienda.servicios"
      :columnas="COLUMNAS"
      :clave-fila="(servicio) => servicio.id"
      :texto-busqueda="(servicio) => [servicio.cliente, servicio.nombre]"
      etiqueta="Servicios"
      nombre-plural="servicios"
      nombre-singular="servicio"
      :orden-inicial="{ clave: 'cliente', direccion: 'asc' }"
      :cargando="tienda.cargando"
      vacio="Todavía no hay servicios."
      :sin-resultados="(termino) => `Ningún servicio coincide con «${termino}».`"
    >
      <template #barra>
        <Button type="button" variant="success" @click="abrirFormulario">
          <Plus aria-hidden="true" />Nuevo servicio
        </Button>
      </template>
      <template #celda-cliente="{ fila }">
        <span class="[overflow-wrap:anywhere]">{{ fila.cliente }}</span>
      </template>
      <template #celda-nombre="{ fila }">
        <span class="flex items-center gap-2">
          <Server class="size-4 shrink-0 text-emerald-500" aria-hidden="true" />
          <RouterLink
            :to="`/servicios/${fila.id}`"
            class="min-w-0 font-medium [overflow-wrap:anywhere] hover:underline"
            >{{ fila.nombre }}</RouterLink
          >
        </span>
      </template>
    </TablaDatos>

    <Dialog :open="formularioAbierto" @update:open="(abierto) => !abierto && cerrarFormulario()">
      <DialogContent sin-aspa class="flex max-w-lg flex-col gap-0 overflow-hidden p-0">
        <DialogHeader class="p-4">
          <DialogTitle>Nuevo servicio</DialogTitle>
          <DialogDescription class="sr-only">Cliente y nombre del servicio.</DialogDescription>
        </DialogHeader>
        <form
          aria-label="Crear servicio"
          class="flex flex-col gap-4 px-4 pb-4"
          novalidate
          @submit.prevent="crear"
        >
          <div class="grid min-w-0 gap-1.5">
            <Label :for="ID_CLIENTE">Cliente</Label>
            <Input
              :id="ID_CLIENTE"
              v-model="cliente"
              required
              autocomplete="off"
              :aria-invalid="errores.cliente ? true : undefined"
              :aria-describedby="errores.cliente ? 'error-cliente-servicio-nuevo' : undefined"
            />
            <p
              v-if="errores.cliente"
              id="error-cliente-servicio-nuevo"
              class="text-destructive text-sm"
              role="alert"
            >
              {{ errores.cliente }}
            </p>
          </div>
          <div class="grid min-w-0 gap-1.5">
            <Label for="nombre-servicio-nuevo">Nombre del servicio</Label>
            <Input
              id="nombre-servicio-nuevo"
              v-model="nombre"
              required
              autocomplete="off"
              :aria-invalid="errores.nombre ? true : undefined"
              :aria-describedby="errores.nombre ? 'error-nombre-servicio-nuevo' : undefined"
            />
            <p
              v-if="errores.nombre"
              id="error-nombre-servicio-nuevo"
              class="text-destructive text-sm"
              role="alert"
            >
              {{ errores.nombre }}
            </p>
          </div>
          <p v-if="errorFormulario" class="text-destructive text-sm" role="alert">
            {{ errorFormulario }}
          </p>
          <div class="flex justify-end gap-2">
            <Button type="button" variant="outline" @click="cerrarFormulario">Cancelar</Button>
            <Button type="submit" variant="success" :disabled="guardando">Crear servicio</Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  </section>
</template>
