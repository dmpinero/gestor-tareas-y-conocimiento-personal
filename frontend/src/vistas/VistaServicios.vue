<script setup lang="ts">
import { Server } from '@lucide/vue'
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import {
  etiquetaServicio,
  useTiendaServicios,
  validarServicio,
  type ErroresServicio,
} from '@/stores/servicios'

// Sección «Servicios»: lista los servicios (cada uno con su página) y permite
// crear uno nuevo. La tienda es la misma que usa la barra lateral, así que el
// servicio creado aparece también allí sin recargar.
const tienda = useTiendaServicios()

onMounted(() => {
  void tienda.cargar()
})

// Sin `maxlength` en los campos: así se ve el mensaje del límite en vez de
// cortar lo que se pega.
const cliente = ref('')
const nombre = ref('')
const errores = ref<ErroresServicio>({})
const guardando = ref(false)

async function crear(): Promise<void> {
  const validacion = validarServicio({ cliente: cliente.value, nombre: nombre.value })
  errores.value = 'errores' in validacion ? validacion.errores : {}
  if ('errores' in validacion) return
  guardando.value = true
  const creado = await tienda.crear(validacion.datos)
  guardando.value = false
  if (!creado) return
  cliente.value = ''
  nombre.value = ''
}
</script>

<template>
  <section class="w-full min-w-0">
    <h2 class="text-xl font-semibold">Servicios</h2>
    <p class="text-muted-foreground mt-1 text-sm">
      Cada servicio tiene su propia página y aparece bajo «Servicios» en el menú lateral.
    </p>

    <form
      aria-label="Crear servicio"
      class="mt-6 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-start"
      novalidate
      @submit.prevent="crear"
    >
      <div class="grid min-w-0 gap-1.5">
        <Label for="cliente-servicio-nuevo">Cliente</Label>
        <Input
          id="cliente-servicio-nuevo"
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
      <Button type="submit" class="sm:mt-[1.375rem]" :disabled="guardando">Crear servicio</Button>
    </form>

    <p v-if="tienda.error" class="text-destructive mt-4 text-sm" role="alert">{{ tienda.error }}</p>

    <p
      v-if="!tienda.cargando && tienda.servicios.length === 0"
      class="text-muted-foreground mt-6 text-sm"
    >
      Todavía no hay servicios.
    </p>

    <ul v-else class="mt-6 grid gap-2" aria-label="Servicios">
      <li v-for="servicio in tienda.servicios" :key="servicio.id">
        <RouterLink
          :to="`/servicios/${servicio.id}`"
          class="bg-background hover:bg-accent flex items-center gap-2 rounded-md border p-3 text-sm [overflow-wrap:anywhere]"
        >
          <Server class="size-4 shrink-0 text-emerald-500" aria-hidden="true" />
          <span>{{ etiquetaServicio(servicio) }}</span>
        </RouterLink>
      </li>
    </ul>
  </section>
</template>
