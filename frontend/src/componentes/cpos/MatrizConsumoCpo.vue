<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import { actualizarConsumo, crearConsumo, eliminarConsumo } from '@/api/cpos'
import type { CpoDetalle, Persona } from '@/api/tipos'
import {
  calcularMatrizCpo,
  formatearEuros,
  formatearHoras,
  formatearMes,
  MAX_HORAS_CONSUMO,
  validarHoras,
  type FilaMatrizCpo,
} from '@/lib/cpos'

// Matriz de consumo de una CPO en un año (la pestaña «Intervenciones remotas»
// de la Excel): los 12 meses en filas y sus personas en columnas, con el total
// de horas del mes, sus € (total × tarifa) y el saldo al inicio y al final del
// mes (en €, o en horas si la CPO no tiene tarifa), en rojo si es negativo.
//
// Cada celda se edita en el sitio y se guarda al salir de ella o con Enter:
// escribir crea o modifica el consumo y vaciarla lo borra. Escape deshace lo
// escrito. Si la API falla, la celda conserva lo escrito y su mensaje se muestra
// debajo. La CPO recalculada que devuelve la API se emite en `actualizada`.
const props = defineProps<{ cpo: CpoDetalle; anio: number }>()
const emit = defineEmits<{ actualizada: [cpo: CpoDetalle] }>()

const matriz = computed(() => calcularMatrizCpo(props.cpo, props.anio))
const unidadSaldo = computed(() => (matriz.value.enEuros ? '€' : 'h'))

function clave(mes: string, persona: Persona): string {
  return `${mes}|${persona.id}`
}

function nombreMes(mes: string): string {
  return formatearMes(mes).split(' de ')[0] ?? mes
}

function etiquetaCelda(mes: string, persona: Persona): string {
  return `${persona.nombre} en ${formatearMes(mes)}`
}

function saldo(valor: number): string {
  return matriz.value.enEuros ? formatearEuros(valor) : formatearHoras(valor)
}

function horasOVacio(horas: number): string {
  return horas ? formatearHoras(horas) : ''
}

// Lo escrito en cada celda, el error de cada celda y las que se están guardando.
const borradores = ref<Record<string, string>>({})
const errores = ref<Record<string, string>>({})
const enCurso = new Set<string>()
let claveEnfocada: string | null = null

function valorGuardado(fila: FilaMatrizCpo, persona: Persona): string {
  const consumo = fila.celdas[persona.id]
  return consumo ? formatearHoras(consumo.horas) : ''
}

// Al cambiar la CPO o el año se rehacen los borradores, salvo los de la celda
// en la que se está escribiendo y los de las celdas con error.
watch(
  matriz,
  (actual) => {
    const nuevos: Record<string, string> = {}
    for (const fila of actual.filas) {
      for (const persona of actual.personas) {
        const k = clave(fila.mes, persona)
        const conservar = k === claveEnfocada || k in errores.value
        nuevos[k] = conservar ? (borradores.value[k] ?? '') : valorGuardado(fila, persona)
      }
    }
    borradores.value = nuevos
  },
  { immediate: true },
)

function quitarError(k: string): void {
  if (!(k in errores.value)) return
  const resto = { ...errores.value }
  delete resto[k]
  errores.value = resto
}

function escribir(k: string, evento: Event): void {
  borradores.value[k] = (evento.target as HTMLInputElement).value
}

function revertir(fila: FilaMatrizCpo, persona: Persona): void {
  const k = clave(fila.mes, persona)
  borradores.value[k] = valorGuardado(fila, persona)
  quitarError(k)
}

function alEnfocar(k: string): void {
  claveEnfocada = k
}

function alSalir(fila: FilaMatrizCpo, persona: Persona): void {
  claveEnfocada = null
  void guardar(fila, persona)
}

async function guardar(fila: FilaMatrizCpo, persona: Persona): Promise<void> {
  const k = clave(fila.mes, persona)
  if (enCurso.has(k)) return
  const consumo = fila.celdas[persona.id]
  const texto = (borradores.value[k] ?? '').trim()
  let operacion: () => Promise<CpoDetalle>
  if (texto === '') {
    quitarError(k)
    if (!consumo) return
    operacion = () => eliminarConsumo(props.cpo.id, consumo.id)
  } else {
    const validacion = validarHoras(texto, MAX_HORAS_CONSUMO)
    if ('error' in validacion) {
      errores.value = { ...errores.value, [k]: validacion.error }
      return
    }
    if (consumo && validacion.horas === consumo.horas) {
      quitarError(k)
      borradores.value[k] = formatearHoras(consumo.horas)
      return
    }
    operacion = consumo
      ? () => actualizarConsumo(props.cpo.id, consumo.id, validacion.horas)
      : () =>
          crearConsumo(props.cpo.id, {
            persona_id: persona.id,
            mes: fila.mes,
            horas: validacion.horas,
          })
  }
  enCurso.add(k)
  try {
    const actualizada = await operacion()
    quitarError(k)
    emit('actualizada', actualizada)
  } catch (motivo) {
    errores.value = { ...errores.value, [k]: (motivo as Error).message }
  } finally {
    enCurso.delete(k)
  }
}

/** Errores visibles bajo la matriz, en el orden de las celdas. */
const listaErrores = computed(() =>
  matriz.value.filas.flatMap((fila) =>
    matriz.value.personas.flatMap((persona) => {
      const k = clave(fila.mes, persona)
      const mensaje = errores.value[k]
      return mensaje ? [{ clave: k, texto: `${etiquetaCelda(fila.mes, persona)}: ${mensaje}` }] : []
    }),
  ),
)

function idError(k: string): string {
  return `error-celda-${k.replace('|', '-')}`
}
</script>

<template>
  <div>
    <div class="bg-background max-w-full overflow-x-auto rounded-md border">
      <table
        class="w-full min-w-max text-sm"
        data-testid="matriz-cpo"
        :aria-label="`Consumo de la CPO ${cpo.codigo} en ${anio}`"
      >
        <thead class="text-muted-foreground bg-muted/40 text-left">
          <tr>
            <th scope="col" class="p-2 font-medium">Mes {{ anio }}</th>
            <th scope="col" class="p-2 text-right font-medium">Total horas</th>
            <th v-if="matriz.enEuros" scope="col" class="p-2 text-right font-medium">€ del mes</th>
            <th
              v-for="persona in matriz.personas"
              :key="persona.id"
              scope="col"
              class="p-2 text-right font-medium"
            >
              Horas {{ persona.nombre }}
            </th>
            <th scope="col" class="p-2 text-right font-medium">
              Saldo inicio mes ({{ unidadSaldo }})
            </th>
            <th scope="col" class="p-2 text-right font-medium">
              Saldo fin mes ({{ unidadSaldo }})
            </th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="fila in matriz.filas"
            :key="fila.mes"
            :data-mes-matriz="fila.mes"
            class="border-t"
          >
            <th scope="row" class="p-2 text-left font-medium">{{ nombreMes(fila.mes) }}</th>
            <td class="p-2 text-right font-medium tabular-nums">{{ horasOVacio(fila.total) }}</td>
            <td v-if="matriz.enEuros" class="p-2 text-right whitespace-nowrap tabular-nums">
              {{ fila.total ? formatearEuros(fila.euros ?? 0) : '' }}
            </td>
            <td v-for="persona in matriz.personas" :key="persona.id" class="p-1 text-right">
              <input
                :value="borradores[clave(fila.mes, persona)]"
                class="border-input focus-visible:border-ring focus-visible:ring-ring/50 aria-invalid:border-destructive aria-invalid:ring-destructive/20 h-8 w-20 rounded-md border bg-transparent px-2 text-right tabular-nums outline-none focus-visible:ring-[3px]"
                inputmode="decimal"
                autocomplete="off"
                :aria-label="`Horas de ${etiquetaCelda(fila.mes, persona)}`"
                :aria-invalid="clave(fila.mes, persona) in errores ? true : undefined"
                :aria-describedby="
                  clave(fila.mes, persona) in errores
                    ? idError(clave(fila.mes, persona))
                    : undefined
                "
                @input="escribir(clave(fila.mes, persona), $event)"
                @focus="alEnfocar(clave(fila.mes, persona))"
                @blur="alSalir(fila, persona)"
                @keydown.enter.prevent="guardar(fila, persona)"
                @keydown.esc.prevent="revertir(fila, persona)"
              />
            </td>
            <td
              class="p-2 text-right whitespace-nowrap tabular-nums"
              :class="{ 'text-destructive font-medium': fila.saldoInicio < 0 }"
            >
              {{ saldo(fila.saldoInicio) }}
            </td>
            <td
              class="p-2 text-right whitespace-nowrap tabular-nums"
              :class="{ 'text-destructive font-medium': fila.saldoFin < 0 }"
            >
              {{ saldo(fila.saldoFin) }}
            </td>
          </tr>
        </tbody>
        <tfoot>
          <tr class="border-t font-semibold">
            <th scope="row" class="p-2 text-left">Total {{ anio }}</th>
            <td class="p-2 text-right tabular-nums">{{ formatearHoras(matriz.totales.total) }}</td>
            <td v-if="matriz.enEuros" class="p-2 text-right whitespace-nowrap tabular-nums">
              {{ formatearEuros(matriz.totales.euros ?? 0) }}
            </td>
            <td
              v-for="persona in matriz.personas"
              :key="persona.id"
              class="p-2 text-right tabular-nums"
            >
              {{ formatearHoras(matriz.totales.porPersona[persona.id] ?? 0) }}
            </td>
            <td />
            <td />
          </tr>
        </tfoot>
      </table>
    </div>
    <div v-if="listaErrores.length > 0" class="mt-2 grid gap-1" data-testid="errores-matriz">
      <p
        v-for="error in listaErrores"
        :id="idError(error.clave)"
        :key="error.clave"
        class="text-destructive text-sm"
        role="alert"
      >
        {{ error.texto }}
      </p>
    </div>
  </div>
</template>
