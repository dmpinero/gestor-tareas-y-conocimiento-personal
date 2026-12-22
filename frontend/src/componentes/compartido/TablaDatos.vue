<script setup lang="ts" generic="T">
import { Search } from '@lucide/vue'
import { computed, useId, useSlots } from 'vue'

import CabeceraOrdenable from '@/componentes/compartido/CabeceraOrdenable.vue'
import {
  CLASE_FILA_CABECERA,
  CLASE_NUMERO,
  CLASE_SUPERFICIE,
  CLASE_VACIO,
  claseFila,
} from '@/componentes/cpos/estilos'
import { Button } from '@/componentes/ui/button'
import { Input } from '@/componentes/ui/input'
import { Label } from '@/componentes/ui/label'
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/componentes/ui/table'
import { useBusquedaTabla } from '@/composables/useBusquedaTabla'
import {
  type Comparador,
  type Direccion,
  useOrdenacionTabla,
  valorAriaSort,
} from '@/composables/useOrdenacionTabla'

// La tabla de resultados común de la aplicación, con el aspecto de «Mi trabajo»:
// una barra en su tarjeta con el buscador (sin distinguir mayúsculas ni acentos),
// el contador de filas y lo que se ponga en el slot `barra` (p. ej. «+ Nueva …»),
// y debajo la tabla en otra tarjeta: cabecera gris fija al desplazar, orden al
// pulsar las columnas que tienen comparador, filas en cebra, columnas numéricas
// a la derecha y las acciones (slot `acciones`) al final. Cada celda pinta su
// valor (o «—» si no tiene) salvo que se dé el slot `celda-<clave>`. El slot
// `pie` (filas de totales) va en un <tfoot> y recibe las filas visibles.
export interface ColumnaTabla<F> {
  clave: string
  titulo: string
  /** Si tiene, la columna se ordena al pulsar su cabecera. */
  ordenar?: Comparador<F>
  /** Alineada a la derecha y con cifras de ancho fijo. */
  numerica?: boolean
  /** Lo que se pinta por defecto; si no, la propiedad `clave` de la fila. */
  valor?: (fila: F) => string | number | null | undefined
  /** Clases extra para las celdas de la columna (cabecera incluida). */
  clase?: string
  /** Explicación de la columna, al pasar el ratón por su cabecera. */
  ayuda?: string
}

const props = withDefaults(
  defineProps<{
    filas: T[]
    columnas: ColumnaTabla<T>[]
    claveFila: (fila: T) => string | number
    /** Textos de la fila en los que busca el buscador. */
    textoBusqueda: (fila: T) => Array<string | null | undefined>
    /** Nombre accesible de la tabla. */
    etiqueta: string
    /** Para el contador y el buscador: «personas», «servicios»… */
    nombrePlural: string
    nombreSingular?: string
    ordenInicial?: { clave: string; direccion: Direccion }
    cargando?: boolean
    /** Texto cuando no hay ninguna fila (sin buscar). */
    vacio?: string
    /** Texto cuando la búsqueda no encuentra nada. */
    sinResultados?: (termino: string) => string
    /** Atributos propios de cada fila (p. ej. `data-*` para localizarla). */
    atributosFila?: (fila: T) => Record<string, string | undefined>
    /** Clases extra de cada fila (p. ej. un resaltado), además de la cebra. */
    claseFila?: (fila: T) => string
  }>(),
  {
    nombreSingular: undefined,
    ordenInicial: undefined,
    cargando: false,
    vacio: 'Todavía no hay nada.',
    sinResultados: (termino: string) => `Ninguna fila coincide con «${termino}».`,
    atributosFila: undefined,
    claseFila: undefined,
  },
)

const slots = useSlots()
const idBuscador = useId()

const filas = computed(() => props.filas)
const { busqueda, filasFiltradas } = useBusquedaTabla(filas, (fila) => props.textoBusqueda(fila))

// Las columnas de una tabla no cambian una vez montada: sus comparadores se
// toman al crearla.
const comparadores: Record<string, Comparador<T>> = Object.fromEntries(
  props.columnas
    .filter((columna) => columna.ordenar)
    .map((columna) => [columna.clave, columna.ordenar as Comparador<T>]),
)
const { campo, direccion, ordenarPor, filasOrdenadas } = useOrdenacionTabla(
  filasFiltradas,
  comparadores,
)
if (props.ordenInicial) {
  campo.value = props.ordenInicial.clave
  direccion.value = props.ordenInicial.direccion
}

const hayAcciones = computed(() => Boolean(slots.acciones))

const contador = computed(() => {
  const total = props.filas.length
  const nombre = total === 1 ? (props.nombreSingular ?? props.nombrePlural) : props.nombrePlural
  const visibles = filasFiltradas.value.length
  return visibles === total ? `${total} ${nombre}` : `${visibles} de ${total} ${nombre}`
})

function valorCelda(fila: T, columna: ColumnaTabla<T>): string {
  const valor = columna.valor
    ? columna.valor(fila)
    : (fila as Record<string, unknown>)[columna.clave]
  return valor === null || valor === undefined || valor === '' ? '—' : String(valor)
}

function claseColumna(columna: ColumnaTabla<T>): string {
  return [columna.numerica ? CLASE_NUMERO : '', columna.clase ?? ''].join(' ').trim()
}
</script>

<template>
  <div class="min-w-0">
    <div :class="`${CLASE_SUPERFICIE} flex flex-wrap items-center gap-2 p-3`">
      <div class="relative w-full sm:w-72">
        <Label :for="idBuscador" class="sr-only">Buscar {{ props.nombrePlural }}</Label>
        <Search
          class="text-muted-foreground pointer-events-none absolute top-2.5 left-2.5 size-4"
          aria-hidden="true"
        />
        <Input
          :id="idBuscador"
          v-model="busqueda"
          type="search"
          autocomplete="off"
          :placeholder="`Buscar ${props.nombrePlural}…`"
          class="pl-8"
        />
      </div>
      <span
        data-contador
        class="text-muted-foreground text-sm tabular-nums"
        role="status"
        aria-live="polite"
        >{{ contador }}</span
      >
      <div v-if="slots.barra" class="ml-auto flex flex-wrap items-center gap-2">
        <slot name="barra" />
      </div>
    </div>

    <p v-if="props.cargando && props.filas.length === 0" :class="`${CLASE_VACIO} mt-4`">
      Cargando…
    </p>
    <p v-else-if="props.filas.length === 0" :class="`${CLASE_VACIO} mt-4`">{{ props.vacio }}</p>
    <div v-else :class="`${CLASE_SUPERFICIE} mt-4 max-h-[70vh] overflow-auto`" data-tabla-datos>
      <table class="w-full caption-bottom text-sm" :aria-label="props.etiqueta">
        <TableHeader class="bg-muted sticky top-0 z-20">
          <TableRow :class="CLASE_FILA_CABECERA">
            <TableHead
              v-for="(columna, indice) in props.columnas"
              :key="columna.clave"
              scope="col"
              :title="columna.ayuda"
              :class="[claseColumna(columna), indice === 0 ? 'pl-3' : ''].join(' ')"
              :aria-sort="
                columna.ordenar ? valorAriaSort(campo === columna.clave, direccion) : undefined
              "
            >
              <CabeceraOrdenable
                v-if="columna.ordenar"
                :activo="campo === columna.clave"
                :direccion="direccion"
                :class="columna.numerica ? 'justify-end' : ''"
                @ordenar="ordenarPor(columna.clave)"
                >{{ columna.titulo }}</CabeceraOrdenable
              >
              <template v-else>{{ columna.titulo }}</template>
            </TableHead>
            <TableHead v-if="hayAcciones" scope="col" class="w-0 pr-3"
              ><span class="sr-only">Acciones</span></TableHead
            >
          </TableRow>
        </TableHeader>
        <TableBody>
          <TableRow
            v-for="(fila, indice) in filasOrdenadas"
            :key="props.claveFila(fila)"
            v-bind="props.atributosFila?.(fila) ?? {}"
            :class="[claseFila(indice), props.claseFila?.(fila) ?? ''].join(' ').trim()"
          >
            <TableCell
              v-for="(columna, indiceColumna) in props.columnas"
              :key="columna.clave"
              :class="
                [
                  claseColumna(columna),
                  indiceColumna === 0 ? 'pl-3' : '',
                  columna.numerica ? 'whitespace-nowrap' : 'whitespace-normal',
                ]
                  .join(' ')
                  .trim()
              "
            >
              <slot :name="`celda-${columna.clave}`" :fila="fila">{{
                valorCelda(fila, columna)
              }}</slot>
            </TableCell>
            <TableCell v-if="hayAcciones" class="w-0 pr-3 text-right whitespace-nowrap">
              <slot name="acciones" :fila="fila" />
            </TableCell>
          </TableRow>
        </TableBody>
        <tfoot v-if="slots.pie && filasOrdenadas.length > 0">
          <slot name="pie" :filas="filasOrdenadas" />
        </tfoot>
      </table>
      <div
        v-if="filasOrdenadas.length === 0"
        data-sin-resultados
        class="flex flex-wrap items-center gap-2 p-4 text-sm"
      >
        <span class="text-muted-foreground">{{ props.sinResultados(busqueda.trim()) }}</span>
        <Button type="button" variant="outline" size="sm" @click="busqueda = ''"
          >Limpiar búsqueda</Button
        >
      </div>
    </div>
  </div>
</template>
