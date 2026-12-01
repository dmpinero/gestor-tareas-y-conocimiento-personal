<script setup lang="ts">
import { ArrowLeft, Pencil, Trash2 } from '@lucide/vue'
import { computed, nextTick, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import {
  actualizarConsumo,
  actualizarCpo,
  crearConsumo,
  eliminarConsumo,
  eliminarCpo,
  obtenerCpo,
} from '@/api/cpos'
import { listarPersonasServicio } from '@/api/personas'
import type { ConsumoCpo, CpoDetalle, Persona } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import BarraConsumoCpo from '@/componentes/cpos/BarraConsumoCpo.vue'
import FormularioCpo from '@/componentes/cpos/FormularioCpo.vue'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import {
  agruparPorMes,
  formatearHoras,
  formatearMes,
  MAX_HORAS_CONSUMO,
  validarHoras,
} from '@/lib/cpos'
import { etiquetaServicio } from '@/stores/servicios'

// Página de una CPO: sus datos, la barra de consumo y el histórico mes a mes
// desglosado por persona, con el alta, la edición y el borrado de consumos.
// Cada operación sobre consumos devuelve la CPO recalculada, que sustituye a la
// mostrada. También permite editar y borrar la CPO.
const props = defineProps<{ id: string }>()
const router = useRouter()

const idCpo = computed(() => (/^\d+$/.test(props.id) ? Number(props.id) : null))
const cpo = ref<CpoDetalle | null>(null)

type Estado = 'cargando' | 'listo' | 'no-encontrada' | 'error'
const estado = ref<Estado>('cargando')
const errorCarga = ref<string | null>(null)

const meses = computed(() => agruparPorMes(cpo.value?.consumos ?? []))

function etiquetaConsumo(consumo: ConsumoCpo): string {
  return `${consumo.persona.nombre} en ${formatearMes(consumo.mes)}`
}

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

async function guardarCpo(datos: {
  codigo: string
  horas: number
  personas: number[]
}): Promise<void> {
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

// --- Añadir consumo ------------------------------------------------------------------
const personaNueva = ref<number | null>(null)
const mesNuevo = ref('')
const horasNuevas = ref<string | number | null>('')
const erroresNuevo = ref<{ persona?: string; mes?: string; horas?: string }>({})
const errorNuevo = ref<string | null>(null)
const anadiendo = ref(false)

async function anadirConsumo(): Promise<void> {
  if (!cpo.value) return
  const errores: { persona?: string; mes?: string; horas?: string } = {}
  if (personaNueva.value === null) errores.persona = 'Elige la persona.'
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(mesNuevo.value)) errores.mes = 'Elige el mes.'
  const horas = validarHoras(horasNuevas.value, MAX_HORAS_CONSUMO)
  if ('error' in horas) errores.horas = horas.error
  erroresNuevo.value = errores
  errorNuevo.value = null
  if (errores.persona || errores.mes || 'error' in horas || personaNueva.value === null) return
  anadiendo.value = true
  try {
    cpo.value = await crearConsumo(cpo.value.id, {
      persona_id: personaNueva.value,
      mes: mesNuevo.value,
      horas: horas.horas,
    })
    personaNueva.value = null
    horasNuevas.value = ''
  } catch (motivo) {
    errorNuevo.value = (motivo as Error).message
  } finally {
    anadiendo.value = false
  }
}

// --- Editar las horas de un consumo ----------------------------------------------------
const idConsumoEditando = ref<number | null>(null)
const horasEditando = ref<string | number | null>('')
const errorConsumo = ref<string | null>(null)

async function empezarEdicionConsumo(consumo: ConsumoCpo): Promise<void> {
  idConsumoEditando.value = consumo.id
  horasEditando.value = String(consumo.horas)
  errorConsumo.value = null
  await nextTick()
  document.getElementById(`horas-consumo-${consumo.id}`)?.focus()
}

async function guardarConsumo(consumo: ConsumoCpo): Promise<void> {
  if (!cpo.value) return
  const horas = validarHoras(horasEditando.value, MAX_HORAS_CONSUMO)
  if ('error' in horas) {
    errorConsumo.value = horas.error
    return
  }
  try {
    cpo.value = await actualizarConsumo(cpo.value.id, consumo.id, horas.horas)
    idConsumoEditando.value = null
  } catch (motivo) {
    errorConsumo.value = (motivo as Error).message
  }
}

// --- Borrar (un consumo o la CPO), con confirmación --------------------------------------
const consumoABorrar = ref<ConsumoCpo | null>(null)
const borrandoCpo = ref(false)
const procesando = ref(false)
const errorDialogo = ref<string | null>(null)

function pedirBorrarConsumo(consumo: ConsumoCpo): void {
  errorDialogo.value = null
  consumoABorrar.value = consumo
}

function pedirBorrarCpo(): void {
  errorDialogo.value = null
  borrandoCpo.value = true
}

function alCambiarConfirmacion(abierta: boolean): void {
  if (abierta || procesando.value) return
  consumoABorrar.value = null
  borrandoCpo.value = false
}

async function confirmarBorrarConsumo(): Promise<void> {
  const consumo = consumoABorrar.value
  if (!cpo.value || !consumo || procesando.value) return
  procesando.value = true
  try {
    cpo.value = await eliminarConsumo(cpo.value.id, consumo.id)
    consumoABorrar.value = null
  } catch (motivo) {
    errorDialogo.value = (motivo as Error).message
  } finally {
    procesando.value = false
  }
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
    idConsumoEditando.value = null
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
  <section class="max-w-3xl">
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
        class="mt-6"
        id-base="cpo-editar"
        :etiqueta="`Editar la CPO ${cpo.codigo}`"
        texto-guardar="Guardar"
        :personas-disponibles="personasServicio"
        :inicial="{ codigo: cpo.codigo, horas: cpo.horas, personas: cpo.personas.map((p) => p.id) }"
        :guardando="guardandoCpo"
        :error="errorCpo"
        @guardar="guardarCpo"
        @cancelar="editando = false"
      />

      <template v-else>
        <dl class="bg-background mt-6 grid gap-3 rounded-md border p-4 text-sm">
          <div class="grid gap-0.5">
            <dt class="text-muted-foreground">Servicio</dt>
            <dd class="[overflow-wrap:anywhere]">{{ etiquetaServicio(cpo.servicio) }}</dd>
          </div>
          <div class="grid gap-0.5">
            <dt class="text-muted-foreground">Horas</dt>
            <dd>{{ formatearHoras(cpo.horas) }} h</dd>
          </div>
          <div class="grid gap-0.5">
            <dt class="text-muted-foreground">Personas</dt>
            <dd>
              <template v-for="(persona, indice) in cpo.personas" :key="persona.id">
                <RouterLink :to="`/personas/${persona.id}`" class="hover:underline">{{
                  persona.nombre
                }}</RouterLink
                ><span v-if="indice < cpo.personas.length - 1">, </span>
              </template>
            </dd>
          </div>
          <BarraConsumoCpo :cpo="cpo" />
        </dl>
        <div class="mt-4 flex gap-2">
          <Button type="button" variant="outline" @click="empezarEdicion">
            <Pencil aria-hidden="true" />
            Editar
          </Button>
          <Button type="button" variant="destructive" @click="pedirBorrarCpo">
            <Trash2 aria-hidden="true" />
            Borrar
          </Button>
        </div>
      </template>

      <section class="mt-8" aria-labelledby="titulo-consumos">
        <h3 id="titulo-consumos" class="text-lg font-semibold">Consumo</h3>

        <form
          aria-label="Añadir consumo"
          class="bg-background mt-3 grid gap-3 rounded-md border p-4 sm:grid-cols-[1fr_auto_8rem_auto] sm:items-start"
          novalidate
          @submit.prevent="anadirConsumo"
        >
          <div class="grid min-w-0 gap-1.5">
            <Label for="persona-consumo-nuevo">Persona</Label>
            <select
              id="persona-consumo-nuevo"
              v-model="personaNueva"
              class="border-input dark:bg-input/30 focus-visible:border-ring focus-visible:ring-ring/50 h-9 w-full min-w-0 rounded-md border bg-transparent px-3 text-sm shadow-xs outline-none focus-visible:ring-[3px]"
              :aria-invalid="erroresNuevo.persona ? true : undefined"
            >
              <option :value="null" disabled>Elige una persona</option>
              <option v-for="persona in cpo.personas" :key="persona.id" :value="persona.id">
                {{ persona.nombre }}
              </option>
            </select>
            <p v-if="erroresNuevo.persona" class="text-destructive text-sm" role="alert">
              {{ erroresNuevo.persona }}
            </p>
          </div>
          <div class="grid min-w-0 gap-1.5">
            <Label for="mes-consumo-nuevo">Mes</Label>
            <Input
              id="mes-consumo-nuevo"
              v-model="mesNuevo"
              type="month"
              :aria-invalid="erroresNuevo.mes ? true : undefined"
            />
            <p v-if="erroresNuevo.mes" class="text-destructive text-sm" role="alert">
              {{ erroresNuevo.mes }}
            </p>
          </div>
          <div class="grid min-w-0 gap-1.5">
            <Label for="horas-consumo-nuevo">Horas</Label>
            <Input
              id="horas-consumo-nuevo"
              v-model="horasNuevas"
              inputmode="decimal"
              autocomplete="off"
              :aria-invalid="erroresNuevo.horas ? true : undefined"
            />
            <p v-if="erroresNuevo.horas" class="text-destructive text-sm" role="alert">
              {{ erroresNuevo.horas }}
            </p>
          </div>
          <Button type="submit" class="sm:mt-[1.375rem]" :disabled="anadiendo">
            Añadir consumo
          </Button>
          <p v-if="errorNuevo" class="text-destructive text-sm sm:col-span-4" role="alert">
            {{ errorNuevo }}
          </p>
        </form>

        <p v-if="cpo.consumos.length === 0" class="text-muted-foreground mt-4 text-sm">
          Todavía no hay consumos.
        </p>
        <section
          v-for="grupo in meses"
          :key="grupo.mes"
          data-mes
          class="bg-background mt-4 rounded-md border p-4"
        >
          <h3 class="font-semibold">{{ formatearMes(grupo.mes) }}</h3>
          <table class="mt-2 w-full text-sm">
            <thead class="text-muted-foreground text-left">
              <tr>
                <th scope="col" class="py-1 font-medium">Persona</th>
                <th scope="col" class="py-1 text-right font-medium">Horas</th>
                <th scope="col" class="w-24 py-1"><span class="sr-only">Acciones</span></th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="consumo in grupo.elementos"
                :key="consumo.id"
                data-consumo
                class="border-t"
              >
                <td v-if="idConsumoEditando === consumo.id" colspan="3" class="py-1.5">
                  <form
                    :aria-label="`Editar horas de ${etiquetaConsumo(consumo)}`"
                    class="flex flex-wrap items-center gap-2"
                    novalidate
                    @submit.prevent="guardarConsumo(consumo)"
                  >
                    <span class="min-w-0 flex-1">{{ consumo.persona.nombre }}</span>
                    <Input
                      :id="`horas-consumo-${consumo.id}`"
                      v-model="horasEditando"
                      class="w-28"
                      inputmode="decimal"
                      autocomplete="off"
                      :aria-label="`Horas de ${etiquetaConsumo(consumo)}`"
                      :aria-invalid="errorConsumo ? true : undefined"
                      @keydown.esc="idConsumoEditando = null"
                    />
                    <Button type="submit" size="sm">Guardar</Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      @click="idConsumoEditando = null"
                    >
                      Cancelar
                    </Button>
                    <p v-if="errorConsumo" class="text-destructive w-full text-sm" role="alert">
                      {{ errorConsumo }}
                    </p>
                  </form>
                </td>
                <template v-else>
                  <td class="py-1.5 [overflow-wrap:anywhere]">{{ consumo.persona.nombre }}</td>
                  <td class="py-1.5 text-right tabular-nums">
                    {{ formatearHoras(consumo.horas) }}
                  </td>
                  <td class="py-1.5 text-right">
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      :aria-label="`Editar horas de ${etiquetaConsumo(consumo)}`"
                      @click="empezarEdicionConsumo(consumo)"
                    >
                      <Pencil aria-hidden="true" />
                    </Button>
                    <Button
                      type="button"
                      size="icon"
                      variant="ghost"
                      :aria-label="`Borrar consumo de ${etiquetaConsumo(consumo)}`"
                      @click="pedirBorrarConsumo(consumo)"
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </td>
                </template>
              </tr>
            </tbody>
            <tfoot>
              <tr class="border-t font-medium">
                <th scope="row" class="py-1.5 text-left">Total del mes</th>
                <td class="py-1.5 text-right tabular-nums" data-testid="total-mes">
                  {{ formatearHoras(grupo.total) }}
                </td>
                <td />
              </tr>
            </tfoot>
          </table>
        </section>
      </section>

      <DialogoConfirmacion
        :abierto="consumoABorrar !== null"
        :titulo="`¿Borrar el consumo de ${consumoABorrar?.persona.nombre ?? ''} de ${consumoABorrar ? formatearMes(consumoABorrar.mes) : ''}?`"
        descripcion="Sus horas volverán a quedar disponibles en la CPO."
        texto-confirmar="Borrar"
        :procesando="procesando"
        :error="errorDialogo"
        @update:abierto="alCambiarConfirmacion"
        @confirmar="confirmarBorrarConsumo"
      />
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
