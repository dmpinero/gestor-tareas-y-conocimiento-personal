<script setup lang="ts">
import { ArrowLeft, Pencil, Trash2 } from '@lucide/vue'
import { computed, nextTick, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import type { ConsumoPendiente, CpoDetalle, CpoResumen, Persona } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import SeccionCposServicio from '@/componentes/cpos/SeccionCposServicio.vue'
import SeccionPendientesServicio from '@/componentes/cpos/SeccionPendientesServicio.vue'
import SeccionPersonasServicio from '@/componentes/cpos/SeccionPersonasServicio.vue'
import SeccionVisionEconomicaServicio from '@/componentes/cpos/SeccionVisionEconomicaServicio.vue'
import { CLASE_TARJETA, CLASE_TITULO_TARJETA } from '@/componentes/cpos/estilos'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { colocarCpo } from '@/lib/cpos'
import {
  etiquetaServicio,
  useTiendaServicios,
  validarServicio,
  type ErroresServicio,
} from '@/stores/servicios'

// Página de un servicio: muestra sus datos y permite editarlos o borrarlo. Lee
// el servicio de la tienda compartida, así que lo que cambia aquí se ve también
// en la barra lateral y en la lista de la sección. Debajo, sus personas, sus
// CPOs (cuyas personas se eligen entre las del servicio) y sus horas pendientes
// de CPO (que, al asignarse, actualizan la CPO en la sección «CPOs»).
const props = defineProps<{ id: string }>()

const tienda = useTiendaServicios()
const router = useRouter()

const idServicio = computed(() => (/^\d+$/.test(props.id) ? Number(props.id) : null))
const servicio = computed(() => tienda.servicios.find((s) => s.id === idServicio.value) ?? null)

const personasServicio = ref<Persona[]>([])
const cposServicio = ref<CpoResumen[]>([])
const pendientesServicio = ref<ConsumoPendiente[]>([])

function alAsignarPendiente(cpo: CpoDetalle): void {
  cposServicio.value = colocarCpo(cposServicio.value, cpo)
}

type Estado = 'cargando' | 'listo' | 'no-encontrado' | 'error'
const estado = ref<Estado>('cargando')
const errorCarga = ref<string | null>(null)

// --- Editar --------------------------------------------------------------------
// Sin `maxlength` en los campos: así se ve el mensaje del límite en vez de
// cortar lo que se pega.
const editando = ref(false)
const cliente = ref('')
const nombre = ref('')
const errores = ref<ErroresServicio>({})
const errorEdicion = ref<string | null>(null)
const guardando = ref(false)

async function empezarEdicion(): Promise<void> {
  if (!servicio.value) return
  cliente.value = servicio.value.cliente
  nombre.value = servicio.value.nombre
  errores.value = {}
  errorEdicion.value = null
  editando.value = true
  await nextTick()
  document.getElementById('cliente-servicio')?.focus()
}

function cancelarEdicion(): void {
  editando.value = false
}

async function guardar(): Promise<void> {
  const id = idServicio.value
  if (id === null) return
  const validacion = validarServicio({ cliente: cliente.value, nombre: nombre.value })
  errores.value = 'errores' in validacion ? validacion.errores : {}
  errorEdicion.value = null
  if ('errores' in validacion) return
  guardando.value = true
  const correcto = await tienda.actualizar(id, validacion.datos)
  guardando.value = false
  if (correcto) editando.value = false
  else errorEdicion.value = tienda.error
}

// Carga el servicio al entrar y al pasar a otro desde la barra lateral.
watch(
  idServicio,
  async (id) => {
    editando.value = false
    personasServicio.value = []
    if (id === null) {
      estado.value = 'no-encontrado'
      return
    }
    estado.value = 'cargando'
    const encontrado = await tienda.obtener(id)
    if (id !== idServicio.value) return
    errorCarga.value = encontrado ? null : tienda.error
    estado.value = encontrado ? 'listo' : errorCarga.value ? 'error' : 'no-encontrado'
  },
  { immediate: true },
)

// --- Borrar, con confirmación ----------------------------------------------------
const confirmando = ref(false)
const procesando = ref(false)
const errorDialogo = ref<string | null>(null)

function pedirBorrar(): void {
  errorDialogo.value = null
  confirmando.value = true
}

function alCambiarConfirmacion(abierta: boolean): void {
  if (abierta || procesando.value) return
  confirmando.value = false
}

async function confirmarBorrar(): Promise<void> {
  const id = idServicio.value
  if (id === null || procesando.value) return
  procesando.value = true
  const correcto = await tienda.eliminar(id)
  procesando.value = false
  if (!correcto) {
    errorDialogo.value = tienda.error
    return
  }
  confirmando.value = false
  await router.push('/servicios')
}
</script>

<template>
  <section class="w-full min-w-0">
    <RouterLink
      to="/servicios"
      class="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />
      Volver a Servicios
    </RouterLink>

    <h2 v-if="estado === 'no-encontrado'" class="mt-2 text-xl font-semibold">
      Servicio no encontrado
    </h2>
    <p v-else-if="estado === 'error'" class="text-destructive mt-4 text-sm" role="alert">
      {{ errorCarga }}
    </p>

    <template v-else-if="servicio">
      <h2 class="mt-2 text-xl font-semibold [overflow-wrap:anywhere]">
        {{ etiquetaServicio(servicio) }}
      </h2>

      <form
        v-if="editando"
        aria-label="Editar servicio"
        :class="`${CLASE_TARJETA} mt-6 grid gap-3`"
        novalidate
        @submit.prevent="guardar"
      >
        <div class="grid gap-1.5">
          <Label for="cliente-servicio">Cliente</Label>
          <Input
            id="cliente-servicio"
            v-model="cliente"
            required
            autocomplete="off"
            :aria-invalid="errores.cliente ? true : undefined"
            :aria-describedby="errores.cliente ? 'error-cliente-servicio' : undefined"
            @keydown.esc="cancelarEdicion"
          />
          <p
            v-if="errores.cliente"
            id="error-cliente-servicio"
            class="text-destructive text-sm"
            role="alert"
          >
            {{ errores.cliente }}
          </p>
        </div>
        <div class="grid gap-1.5">
          <Label for="nombre-servicio">Nombre del servicio</Label>
          <Input
            id="nombre-servicio"
            v-model="nombre"
            required
            autocomplete="off"
            :aria-invalid="errores.nombre ? true : undefined"
            :aria-describedby="errores.nombre ? 'error-nombre-servicio' : undefined"
            @keydown.esc="cancelarEdicion"
          />
          <p
            v-if="errores.nombre"
            id="error-nombre-servicio"
            class="text-destructive text-sm"
            role="alert"
          >
            {{ errores.nombre }}
          </p>
        </div>
        <p v-if="errorEdicion" class="text-destructive text-sm" role="alert">
          {{ errorEdicion }}
        </p>
        <div class="flex gap-2">
          <Button type="submit" variant="success" :disabled="guardando">Guardar</Button>
          <Button type="button" variant="destructive" @click="cancelarEdicion">Cancelar</Button>
        </div>
      </form>

      <template v-else>
        <!-- Tarjeta de datos como las del detalle de una tarea. -->
        <section :class="`${CLASE_TARJETA} mt-6`" aria-labelledby="titulo-datos-servicio">
          <h3 id="titulo-datos-servicio" :class="CLASE_TITULO_TARJETA">Datos del servicio</h3>
          <dl class="grid gap-3 text-sm">
            <div class="grid gap-1 sm:grid-cols-[10rem_1fr]">
              <dt class="text-muted-foreground font-medium">Cliente</dt>
              <dd class="[overflow-wrap:anywhere]">{{ servicio.cliente }}</dd>
            </div>
            <div class="grid gap-1 sm:grid-cols-[10rem_1fr]">
              <dt class="text-muted-foreground font-medium">Nombre del servicio</dt>
              <dd class="[overflow-wrap:anywhere]">{{ servicio.nombre }}</dd>
            </div>
          </dl>
        </section>
        <div class="mt-4 flex gap-2">
          <Button type="button" variant="outline" @click="empezarEdicion">
            <Pencil aria-hidden="true" />
            Editar
          </Button>
          <Button type="button" variant="outline" class="text-destructive" @click="pedirBorrar">
            <Trash2 aria-hidden="true" />
            Borrar
          </Button>
        </div>
      </template>

      <SeccionPersonasServicio
        v-if="idServicio !== null"
        v-model:personas="personasServicio"
        :servicio-id="idServicio"
      />
      <SeccionCposServicio
        v-if="idServicio !== null"
        v-model:cpos="cposServicio"
        :servicio-id="idServicio"
        :personas="personasServicio"
      />
      <SeccionPendientesServicio
        v-if="idServicio !== null"
        :servicio-id="idServicio"
        :personas="personasServicio"
        :cpos="cposServicio"
        @asignado="alAsignarPendiente"
        @cambio="pendientesServicio = $event"
      />
      <SeccionVisionEconomicaServicio
        v-if="idServicio !== null"
        :cpos="cposServicio"
        :pendientes="pendientesServicio"
      />

      <DialogoConfirmacion
        :abierto="confirmando"
        :titulo="`¿Borrar el servicio ${etiquetaServicio(servicio)}?`"
        descripcion="Desaparecerá de la sección y del menú lateral. No se puede deshacer."
        texto-confirmar="Borrar"
        :procesando="procesando"
        :error="errorDialogo"
        @update:abierto="alCambiarConfirmacion"
        @confirmar="confirmarBorrar"
      />
    </template>
  </section>
</template>
