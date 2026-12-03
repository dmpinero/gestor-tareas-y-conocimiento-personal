<script setup lang="ts">
import { ArrowLeft, Pencil, Trash2 } from '@lucide/vue'
import { computed, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { actualizarCpo, eliminarCpo, obtenerCpo } from '@/api/cpos'
import { listarPersonasServicio } from '@/api/personas'
import type { CpoDetalle, Persona } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import BarraConsumoCpo from '@/componentes/cpos/BarraConsumoCpo.vue'
import DatosEconomicosCpo from '@/componentes/cpos/DatosEconomicosCpo.vue'
import FormularioCpo from '@/componentes/cpos/FormularioCpo.vue'
import MatrizConsumoCpo from '@/componentes/cpos/MatrizConsumoCpo.vue'
import {
  CLASE_SELECT,
  CLASE_TARJETA,
  CLASE_TITULO_SECCION,
  CLASE_TITULO_TARJETA,
} from '@/componentes/cpos/estilos'
import { Button } from '@/componentes/ui/button'
import { Label } from '@/componentes/ui/label'
import {
  aniosDisponibles,
  formatearEuros,
  formatearHoras,
  type DatosFormularioCpo,
} from '@/lib/cpos'
import { etiquetaServicio } from '@/stores/servicios'

// Página de una CPO: sus datos (también los económicos), la barra de consumo y
// la matriz de consumo del año elegido (meses × personas, editable celda a
// celda). Cada operación sobre consumos devuelve la CPO recalculada, que
// sustituye a la mostrada. También permite editar y borrar la CPO.
const props = defineProps<{ id: string }>()
const router = useRouter()

const idCpo = computed(() => (/^\d+$/.test(props.id) ? Number(props.id) : null))
const cpo = ref<CpoDetalle | null>(null)

type Estado = 'cargando' | 'listo' | 'no-encontrada' | 'error'
const estado = ref<Estado>('cargando')
const errorCarga = ref<string | null>(null)

// --- Año de la matriz: por defecto el actual; se ofrecen los años con consumos -----
const anioActual = new Date().getFullYear()
const anio = ref(anioActual)
const anios = computed(() =>
  aniosDisponibles(cpo.value?.consumos.map((c) => c.mes) ?? [], anioActual),
)

// --- Editar la CPO ---------------------------------------------------------------
const editando = ref(false)
const personasServicio = ref<Persona[]>([])
const guardandoCpo = ref(false)
const errorCpo = ref<string | null>(null)

async function empezarEdicion(): Promise<void> {
  if (!cpo.value) return
  errorCpo.value = null
  try {
    personasServicio.value = await listarPersonasServicio(cpo.value.servicio.id)
  } catch {
    // Sin la lista del servicio se ofrecen al menos las personas de la CPO.
    personasServicio.value = cpo.value.personas
  }
  editando.value = true
}

async function guardarCpo(datos: DatosFormularioCpo): Promise<void> {
  if (!cpo.value) return
  guardandoCpo.value = true
  errorCpo.value = null
  try {
    cpo.value = await actualizarCpo(cpo.value.id, datos)
    editando.value = false
  } catch (motivo) {
    errorCpo.value = (motivo as Error).message
  } finally {
    guardandoCpo.value = false
  }
}

// --- Borrar la CPO, con confirmación -----------------------------------------------
const borrandoCpo = ref(false)
const procesando = ref(false)
const errorDialogo = ref<string | null>(null)

function pedirBorrarCpo(): void {
  errorDialogo.value = null
  borrandoCpo.value = true
}

function alCambiarConfirmacion(abierta: boolean): void {
  if (abierta || procesando.value) return
  borrandoCpo.value = false
}

async function confirmarBorrarCpo(): Promise<void> {
  if (!cpo.value || procesando.value) return
  procesando.value = true
  const idServicio = cpo.value.servicio.id
  try {
    await eliminarCpo(cpo.value.id)
    borrandoCpo.value = false
    await router.push(`/servicios/${idServicio}`)
  } catch (motivo) {
    errorDialogo.value = (motivo as Error).message
  } finally {
    procesando.value = false
  }
}

// Carga la CPO al entrar y al pasar a otra.
watch(
  idCpo,
  async (id) => {
    editando.value = false
    anio.value = anioActual
    if (id === null) {
      estado.value = 'no-encontrada'
      return
    }
    estado.value = 'cargando'
    try {
      const encontrada = await obtenerCpo(id)
      if (id !== idCpo.value) return
      cpo.value = encontrada
      estado.value = 'listo'
    } catch (motivo) {
      if (id !== idCpo.value) return
      if (motivo instanceof ErrorApi && motivo.estado === 404) estado.value = 'no-encontrada'
      else {
        errorCarga.value = (motivo as Error).message
        estado.value = 'error'
      }
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="max-w-6xl min-w-0">
    <RouterLink
      :to="cpo && estado === 'listo' ? `/servicios/${cpo.servicio.id}` : '/cpos'"
      class="text-muted-foreground hover:text-foreground inline-flex items-center gap-1 text-sm"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />
      Volver a {{ cpo && estado === 'listo' ? etiquetaServicio(cpo.servicio) : 'CPOs' }}
    </RouterLink>

    <h2 v-if="estado === 'no-encontrada'" class="mt-2 text-xl font-semibold">CPO no encontrada</h2>
    <p v-else-if="estado === 'error'" class="text-destructive mt-4 text-sm" role="alert">
      {{ errorCarga }}
    </p>

    <template v-else-if="estado === 'listo' && cpo">
      <h2 class="mt-2 text-xl font-semibold [overflow-wrap:anywhere]">CPO {{ cpo.codigo }}</h2>

      <FormularioCpo
        v-if="editando"
        class="mt-6 max-w-3xl"
        id-base="cpo-editar"
        :etiqueta="`Editar la CPO ${cpo.codigo}`"
        texto-guardar="Guardar"
        :personas-disponibles="personasServicio"
        :inicial="{
          codigo: cpo.codigo,
          horas: cpo.horas,
          personas: cpo.personas.map((p) => p.id),
          descripcion: cpo.descripcion,
          tarifa: cpo.tarifa,
          facturado: cpo.facturado,
          observaciones: cpo.observaciones,
        }"
        :guardando="guardandoCpo"
        :error="errorCpo"
        @guardar="guardarCpo"
        @cancelar="editando = false"
      />

      <template v-else>
        <!-- Tarjeta de datos como las del detalle de una tarea. -->
        <section :class="`${CLASE_TARJETA} mt-6 max-w-3xl`" aria-labelledby="titulo-datos-cpo">
          <h3 id="titulo-datos-cpo" :class="CLASE_TITULO_TARJETA">Datos de la CPO</h3>
          <dl class="grid gap-3 text-sm sm:grid-cols-2" data-testid="datos-cpo">
            <div class="grid content-start gap-1">
              <dt class="text-muted-foreground font-medium">Servicio</dt>
              <dd class="[overflow-wrap:anywhere]">{{ etiquetaServicio(cpo.servicio) }}</dd>
            </div>
            <div v-if="cpo.descripcion" class="grid content-start gap-1">
              <dt class="text-muted-foreground font-medium">Descripción</dt>
              <dd class="[overflow-wrap:anywhere]">{{ cpo.descripcion }}</dd>
            </div>
            <div class="grid content-start gap-1">
              <dt class="text-muted-foreground font-medium">Horas</dt>
              <dd>{{ formatearHoras(cpo.horas) }} h</dd>
            </div>
            <div class="grid content-start gap-1">
              <dt class="text-muted-foreground font-medium">Tarifa</dt>
              <dd>{{ cpo.tarifa === null ? 'Sin tarifa' : `${formatearEuros(cpo.tarifa)}/h` }}</dd>
            </div>
            <div class="grid content-start gap-1">
              <dt class="text-muted-foreground font-medium">Importe</dt>
              <dd>{{ cpo.importe === null ? '—' : formatearEuros(cpo.importe) }}</dd>
            </div>
            <div class="grid content-start gap-1">
              <dt class="text-muted-foreground font-medium">Facturado</dt>
              <dd>{{ formatearEuros(cpo.facturado) }}</dd>
            </div>
            <div class="grid content-start gap-1 sm:col-span-2">
              <dt class="text-muted-foreground font-medium">Personas</dt>
              <dd>
                <template v-for="(persona, indice) in cpo.personas" :key="persona.id">
                  <RouterLink :to="`/personas/${persona.id}`" class="hover:underline">{{
                    persona.nombre
                  }}</RouterLink
                  ><span v-if="indice < cpo.personas.length - 1">, </span>
                </template>
              </dd>
            </div>
            <div v-if="cpo.observaciones" class="grid content-start gap-1 sm:col-span-2">
              <dt class="text-muted-foreground font-medium">Observaciones</dt>
              <dd class="whitespace-pre-line [overflow-wrap:anywhere]">{{ cpo.observaciones }}</dd>
            </div>
            <div class="grid gap-2 border-t pt-3 sm:col-span-2">
              <BarraConsumoCpo :cpo="cpo" />
              <DatosEconomicosCpo :cpo="cpo" />
            </div>
          </dl>
        </section>
        <div class="mt-4 flex gap-2">
          <Button type="button" variant="outline" @click="empezarEdicion">
            <Pencil aria-hidden="true" />
            Editar
          </Button>
          <Button type="button" variant="outline" class="text-destructive" @click="pedirBorrarCpo">
            <Trash2 aria-hidden="true" />
            Borrar
          </Button>
        </div>
      </template>

      <section class="mt-8 min-w-0" aria-labelledby="titulo-consumos">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 id="titulo-consumos" :class="CLASE_TITULO_SECCION">Intervenciones</h3>
          <div class="flex items-center gap-2">
            <Label for="anio-cpo">Año</Label>
            <select id="anio-cpo" v-model.number="anio" :class="`${CLASE_SELECT} w-28`">
              <option v-for="opcion in anios" :key="opcion" :value="opcion">{{ opcion }}</option>
            </select>
          </div>
        </div>
        <p class="text-muted-foreground mt-1 text-sm">
          Escribe las horas de cada persona en su mes; vacía la celda para borrar el consumo.
        </p>
        <MatrizConsumoCpo class="mt-3" :cpo="cpo" :anio="anio" @actualizada="cpo = $event" />
      </section>

      <DialogoConfirmacion
        :abierto="borrandoCpo"
        :titulo="`¿Borrar la CPO ${cpo.codigo}?`"
        descripcion="Se borrarán también sus consumos. No se puede deshacer."
        texto-confirmar="Borrar"
        :procesando="procesando"
        :error="errorDialogo"
        @update:abierto="alCambiarConfirmacion"
        @confirmar="confirmarBorrarCpo"
      />
    </template>
  </section>
</template>
