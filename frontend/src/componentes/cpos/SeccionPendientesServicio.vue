<script setup lang="ts">
import { Pencil, Trash2 } from '@lucide/vue'
import { nextTick, ref, watch } from 'vue'

import {
  actualizarConsumoPendiente,
  asignarConsumoPendiente,
  crearConsumoPendiente,
  eliminarConsumoPendiente,
  listarConsumosPendientes,
} from '@/api/cpos'
import type { ConsumoPendiente, CpoDetalle, CpoResumen, Persona } from '@/api/tipos'
import DialogoConfirmacion from '@/componentes/compartido/DialogoConfirmacion.vue'
import {
  CLASE_FILA_CABECERA,
  CLASE_NUMERO,
  CLASE_SELECT,
  CLASE_SUPERFICIE,
  CLASE_TITULO_SECCION,
  CLASE_VACIO,
  claseFila,
} from '@/componentes/cpos/estilos'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/componentes/ui/table'
import { formatearHoras, formatearMes, MAX_HORAS_CONSUMO, validarHoras } from '@/lib/cpos'
import { porNombre } from '@/stores/personas'

// Sección «Horas pendientes de CPO» de la página de un servicio (las líneas
// «Pdte CPO» de la Excel): horas de una persona del servicio en un mes que
// todavía no tienen CPO. Se añaden, se editan, se borran y, cuando llega la
// CPO, se asignan a una del servicio que tenga a esa persona; la API devuelve
// la CPO recalculada, que se emite en `asignado` para refrescar la sección
// «CPOs». La lista se emite en `cambio` al cargarla y cada vez que cambia.
const props = defineProps<{ servicioId: number; personas: Persona[]; cpos: CpoResumen[] }>()
const emit = defineEmits<{
  asignado: [cpo: CpoDetalle]
  cambio: [pendientes: ConsumoPendiente[]]
}>()

const pendientes = ref<ConsumoPendiente[]>([])
// Cada cambio reemplaza la lista entera, así que basta con vigilar la referencia.
watch(pendientes, (lista) => emit('cambio', lista))
const errorCarga = ref<string | null>(null)

/** Orden de la API: mes descendente y después nombre de persona. */
function ordenar(lista: ConsumoPendiente[]): ConsumoPendiente[] {
  return [...lista].sort((a, b) =>
    a.mes === b.mes ? porNombre(a.persona, b.persona) : b.mes.localeCompare(a.mes),
  )
}

function etiqueta(pendiente: ConsumoPendiente): string {
  return `${pendiente.persona.nombre} en ${formatearMes(pendiente.mes)}`
}

function cposDe(pendiente: ConsumoPendiente): CpoResumen[] {
  return props.cpos.filter((cpo) => cpo.personas.some((p) => p.id === pendiente.persona.id))
}

// --- Añadir ------------------------------------------------------------------------
const personaNueva = ref<number | null>(null)
const mesNuevo = ref('')
const horasNuevas = ref<string | number | null>('')
const erroresNuevo = ref<{ persona?: string; mes?: string; horas?: string }>({})
const errorNuevo = ref<string | null>(null)
const anadiendo = ref(false)

async function anadir(): Promise<void> {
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
    const creado = await crearConsumoPendiente(props.servicioId, {
      persona_id: personaNueva.value,
      mes: mesNuevo.value,
      horas: horas.horas,
    })
    pendientes.value = ordenar([...pendientes.value, creado])
    personaNueva.value = null
    horasNuevas.value = ''
  } catch (motivo) {
    errorNuevo.value = (motivo as Error).message
  } finally {
    anadiendo.value = false
  }
}

// --- Editar las horas ------------------------------------------------------------------
const idEditando = ref<number | null>(null)
const horasEditando = ref<string | number | null>('')
const errorEdicion = ref<string | null>(null)

async function empezarEdicion(pendiente: ConsumoPendiente): Promise<void> {
  idAsignando.value = null
  idEditando.value = pendiente.id
  horasEditando.value = formatearHoras(pendiente.horas)
  errorEdicion.value = null
  await nextTick()
  document.getElementById(`horas-pendiente-${pendiente.id}`)?.focus()
}

async function guardarEdicion(pendiente: ConsumoPendiente): Promise<void> {
  const horas = validarHoras(horasEditando.value, MAX_HORAS_CONSUMO)
  if ('error' in horas) {
    errorEdicion.value = horas.error
    return
  }
  try {
    const actualizado = await actualizarConsumoPendiente(
      props.servicioId,
      pendiente.id,
      horas.horas,
    )
    pendientes.value = pendientes.value.map((p) => (p.id === actualizado.id ? actualizado : p))
    idEditando.value = null
  } catch (motivo) {
    errorEdicion.value = (motivo as Error).message
  }
}

// --- Asignar a una CPO -------------------------------------------------------------------
const idAsignando = ref<number | null>(null)
const cpoElegida = ref<number | null>(null)
const errorAsignar = ref<string | null>(null)
const asignando = ref(false)

function empezarAsignacion(pendiente: ConsumoPendiente): void {
  idEditando.value = null
  idAsignando.value = pendiente.id
  const candidatas = cposDe(pendiente)
  cpoElegida.value = candidatas.length === 1 ? candidatas[0]!.id : null
  errorAsignar.value = null
}

async function asignar(pendiente: ConsumoPendiente): Promise<void> {
  if (cpoElegida.value === null) {
    errorAsignar.value = 'Elige la CPO.'
    return
  }
  asignando.value = true
  errorAsignar.value = null
  try {
    const cpo = await asignarConsumoPendiente(props.servicioId, pendiente.id, cpoElegida.value)
    pendientes.value = pendientes.value.filter((p) => p.id !== pendiente.id)
    idAsignando.value = null
    emit('asignado', cpo)
  } catch (motivo) {
    errorAsignar.value = (motivo as Error).message
  } finally {
    asignando.value = false
  }
}

// --- Borrar, con confirmación ---------------------------------------------------------------
const aBorrar = ref<ConsumoPendiente | null>(null)
const procesando = ref(false)
const errorDialogo = ref<string | null>(null)

function pedirBorrar(pendiente: ConsumoPendiente): void {
  errorDialogo.value = null
  aBorrar.value = pendiente
}

function alCambiarConfirmacion(abierta: boolean): void {
  if (!abierta && !procesando.value) aBorrar.value = null
}

async function confirmarBorrar(): Promise<void> {
  const pendiente = aBorrar.value
  if (!pendiente || procesando.value) return
  procesando.value = true
  try {
    await eliminarConsumoPendiente(props.servicioId, pendiente.id)
    pendientes.value = pendientes.value.filter((p) => p.id !== pendiente.id)
    aBorrar.value = null
  } catch (motivo) {
    errorDialogo.value = (motivo as Error).message
  } finally {
    procesando.value = false
  }
}

// Carga al montarse y al pasar a otro servicio (al final: usa el estado de arriba).
watch(
  () => props.servicioId,
  async (id) => {
    idEditando.value = null
    idAsignando.value = null
    errorCarga.value = null
    try {
      const lista = await listarConsumosPendientes(id)
      if (id === props.servicioId) pendientes.value = lista
    } catch (motivo) {
      errorCarga.value = (motivo as Error).message
    }
  },
  { immediate: true },
)
</script>

<template>
  <section class="mt-8" aria-labelledby="titulo-pendientes-servicio">
    <h3 id="titulo-pendientes-servicio" :class="CLASE_TITULO_SECCION">Horas pendientes de CPO</h3>
    <p class="text-muted-foreground mt-1 text-sm">
      Horas trabajadas sin CPO todavía («Pdte CPO»). Asígnalas a una CPO cuando llegue.
    </p>
    <p v-if="errorCarga" class="text-destructive mt-2 text-sm" role="alert">{{ errorCarga }}</p>

    <form
      aria-label="Añadir horas pendientes"
      :class="`${CLASE_SUPERFICIE} mt-3 grid gap-3 p-3 sm:grid-cols-[1fr_auto_8rem_auto] sm:items-start`"
      novalidate
      @submit.prevent="anadir"
    >
      <div class="grid min-w-0 gap-1.5">
        <Label for="persona-pendiente-nuevo">Persona</Label>
        <select
          id="persona-pendiente-nuevo"
          v-model="personaNueva"
          :class="CLASE_SELECT"
          :aria-invalid="erroresNuevo.persona ? true : undefined"
        >
          <option :value="null" disabled>Elige una persona</option>
          <option v-for="persona in personas" :key="persona.id" :value="persona.id">
            {{ persona.nombre }}
          </option>
        </select>
        <p v-if="erroresNuevo.persona" class="text-destructive text-sm" role="alert">
          {{ erroresNuevo.persona }}
        </p>
      </div>
      <div class="grid min-w-0 gap-1.5">
        <Label for="mes-pendiente-nuevo">Mes</Label>
        <Input
          id="mes-pendiente-nuevo"
          v-model="mesNuevo"
          type="month"
          :aria-invalid="erroresNuevo.mes ? true : undefined"
        />
        <p v-if="erroresNuevo.mes" class="text-destructive text-sm" role="alert">
          {{ erroresNuevo.mes }}
        </p>
      </div>
      <div class="grid min-w-0 gap-1.5">
        <Label for="horas-pendiente-nuevo">Horas</Label>
        <Input
          id="horas-pendiente-nuevo"
          v-model="horasNuevas"
          inputmode="decimal"
          autocomplete="off"
          :aria-invalid="erroresNuevo.horas ? true : undefined"
        />
        <p v-if="erroresNuevo.horas" class="text-destructive text-sm" role="alert">
          {{ erroresNuevo.horas }}
        </p>
      </div>
      <Button type="submit" variant="success" class="sm:mt-[1.375rem]" :disabled="anadiendo">
        Añadir horas pendientes
      </Button>
      <p v-if="errorNuevo" class="text-destructive text-sm sm:col-span-4" role="alert">
        {{ errorNuevo }}
      </p>
    </form>

    <p v-if="!errorCarga && pendientes.length === 0" :class="`${CLASE_VACIO} mt-3`">
      No hay horas pendientes de CPO.
    </p>
    <div v-else-if="pendientes.length > 0" :class="`${CLASE_SUPERFICIE} mt-3 overflow-hidden`">
      <div class="relative w-full overflow-x-auto">
        <table class="w-full caption-bottom text-sm" aria-label="Horas pendientes de CPO">
          <TableHeader class="bg-muted">
            <TableRow :class="CLASE_FILA_CABECERA">
              <TableHead scope="col" class="pl-3">Mes</TableHead>
              <TableHead scope="col">Persona</TableHead>
              <TableHead scope="col" class="text-right">Horas</TableHead>
              <TableHead scope="col"><span class="sr-only">Acciones</span></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            <TableRow
              v-for="(pendiente, indice) in pendientes"
              :key="pendiente.id"
              data-pendiente
              :class="claseFila(indice)"
            >
              <TableCell class="pl-3">{{ formatearMes(pendiente.mes) }}</TableCell>
              <TableCell class="whitespace-normal [overflow-wrap:anywhere]">{{
                pendiente.persona.nombre
              }}</TableCell>
              <TableCell :class="CLASE_NUMERO">{{ formatearHoras(pendiente.horas) }}</TableCell>
              <TableCell class="whitespace-normal">
                <form
                  v-if="idEditando === pendiente.id"
                  :aria-label="`Editar horas pendientes de ${etiqueta(pendiente)}`"
                  class="flex flex-wrap items-center justify-end gap-2"
                  novalidate
                  @submit.prevent="guardarEdicion(pendiente)"
                >
                  <Input
                    :id="`horas-pendiente-${pendiente.id}`"
                    v-model="horasEditando"
                    class="w-24"
                    inputmode="decimal"
                    autocomplete="off"
                    :aria-label="`Horas pendientes de ${etiqueta(pendiente)}`"
                    :aria-invalid="errorEdicion ? true : undefined"
                    @keydown.esc="idEditando = null"
                  />
                  <Button type="submit" size="sm" variant="success">Guardar</Button>
                  <Button type="button" size="sm" variant="destructive" @click="idEditando = null">
                    Cancelar
                  </Button>
                  <p v-if="errorEdicion" class="text-destructive w-full text-sm" role="alert">
                    {{ errorEdicion }}
                  </p>
                </form>
                <form
                  v-else-if="idAsignando === pendiente.id"
                  :aria-label="`Asignar a CPO las horas de ${etiqueta(pendiente)}`"
                  class="flex flex-wrap items-center justify-end gap-2"
                  novalidate
                  @submit.prevent="asignar(pendiente)"
                >
                  <template v-if="cposDe(pendiente).length > 0">
                    <select
                      v-model="cpoElegida"
                      :class="[CLASE_SELECT, 'w-auto']"
                      :aria-label="`CPO para las horas de ${etiqueta(pendiente)}`"
                    >
                      <option :value="null" disabled>Elige una CPO</option>
                      <option v-for="cpo in cposDe(pendiente)" :key="cpo.id" :value="cpo.id">
                        {{ cpo.codigo }}
                      </option>
                    </select>
                    <Button type="submit" size="sm" variant="success" :disabled="asignando"
                      >Asignar</Button
                    >
                  </template>
                  <span v-else class="text-muted-foreground text-sm">
                    Ninguna CPO del servicio tiene a esta persona.
                  </span>
                  <Button type="button" size="sm" variant="destructive" @click="idAsignando = null">
                    Cancelar
                  </Button>
                  <p v-if="errorAsignar" class="text-destructive w-full text-sm" role="alert">
                    {{ errorAsignar }}
                  </p>
                </form>
                <div v-else class="flex items-center justify-end gap-1">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    :aria-label="`Asignar a CPO las horas de ${etiqueta(pendiente)}`"
                    @click="empezarAsignacion(pendiente)"
                    >Asignar a CPO</Button
                  >
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    class="size-8"
                    :aria-label="`Editar horas pendientes de ${etiqueta(pendiente)}`"
                    :title="`Editar horas pendientes de ${etiqueta(pendiente)}`"
                    @click="empezarEdicion(pendiente)"
                  >
                    <Pencil aria-hidden="true" />
                  </Button>
                  <Button
                    type="button"
                    size="icon"
                    variant="ghost"
                    class="text-destructive size-8"
                    :aria-label="`Borrar horas pendientes de ${etiqueta(pendiente)}`"
                    :title="`Borrar horas pendientes de ${etiqueta(pendiente)}`"
                    @click="pedirBorrar(pendiente)"
                  >
                    <Trash2 aria-hidden="true" />
                  </Button>
                </div>
              </TableCell>
            </TableRow>
          </TableBody>
        </table>
      </div>
    </div>

    <DialogoConfirmacion
      :abierto="aBorrar !== null"
      :titulo="`¿Borrar las horas pendientes de ${aBorrar ? etiqueta(aBorrar) : ''}?`"
      descripcion="No se puede deshacer."
      texto-confirmar="Borrar"
      :procesando="procesando"
      :error="errorDialogo"
      @update:abierto="alCambiarConfirmacion"
      @confirmar="confirmarBorrar"
    />
  </section>
</template>
