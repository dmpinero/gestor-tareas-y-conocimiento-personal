<script setup lang="ts">
import {
  ArrowDown,
  ArrowUp,
  ChevronDown,
  CircleDot,
  ChevronRight,
  Layers,
  Link2,
  ChevronsDownUp,
  ChevronsUpDown,
  ListTree,
  MessageSquare,
  MoveRight,
  Plus,
  TriangleAlert,
} from '@lucide/vue'
import { computed, nextTick, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'

import type { DatosSubtarea, EstadoGrupo, GrupoEstados, Subtarea, Tarea } from '@/api/tipos'
import AvatarPersona from '@/componentes/compartido/AvatarPersona.vue'
import BarraEstados from '@/componentes/compartido/BarraEstados.vue'
import AvisoVencimiento from '@/componentes/compartido/AvisoVencimiento.vue'
import BotonFoco from '@/componentes/compartido/BotonFoco.vue'
import SelectorFechaHora from '@/componentes/compartido/SelectorFechaHora.vue'
import BotonSiguientes from '@/componentes/compartido/BotonSiguientes.vue'
import BotonHibernar from '@/componentes/compartido/BotonHibernar.vue'
import ContadorVencimiento from '@/componentes/compartido/ContadorVencimiento.vue'
import InsigniaFoco from '@/componentes/compartido/InsigniaFoco.vue'
import InsigniaHibernada from '@/componentes/compartido/InsigniaHibernada.vue'
import NombreRelacionado from '@/componentes/compartido/NombreRelacionado.vue'
import VencimientoCorto from '@/componentes/compartido/VencimientoCorto.vue'
import { Alerta } from '@/componentes/ui/alerta'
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
import { Popover, PopoverContent, PopoverTrigger } from '@/componentes/ui/popover'
import {
  CLASE_PILDORA,
  colorEstadoTablero,
  colorEtiqueta,
  type ColorEstadoTablero,
} from '@/lib/coloresTarea'
import { coincideBusqueda } from '@/composables/useBusquedaTabla'
import { adelantarGrupoDe, agruparPorSubestado } from '@/lib/agruparPorSubestado'
import { ERROR_FECHA_VENCIMIENTO, aFechaHoraIso, isoAFechaLocal } from '@/lib/fechas'
import { estaHibernada, instanteCongelado } from '@/lib/hibernacion'
import { MAX_NOMBRE_SUBTAREA, validarNombreSubtarea } from '@/lib/subtareas'
import { useTiendaFoco } from '@/stores/foco'
import { useTiendaTareas } from '@/stores/tareas'

// Tablero de las tareas de un grupo de estados: una columna por estado, en el
// orden de Ajustes. `tareas` llega ya filtrada y ordenada por quien lo usa.
// Las tarjetas se mueven arrastrándolas o con "Mover a…" (teclado y lectores
// de pantalla); se guarda con `PATCH /tareas/{id}/estado` y la tarjeta se
// recoloca con la respuesta. Cada columna se ordena por vencimiento (por
// defecto) o, en modo "Manual", arrastrando o con "Subir"/"Bajar" del mismo
// menú; ese orden es solo visual y se recuerda en este navegador. Abrir el detalle y el alta son cosa del padre.
// Cada columna lleva una cabecera del color de su estado (por posición, como
// la píldora de la tabla) y una barra resume cuántas tareas hay en cada uno.
// Las subtareas se despliegan bajo su tarjeta, donde también se añaden.
// Con el filtro "Asignado a" activo, `personasResaltadas` son las personas
// elegidas: sus tareas y subtareas se resaltan, y las tarjetas con subtareas
// suyas se despliegan. Con `busqueda` (el texto del buscador), las subtareas
// cuyo nombre coincide se marcan y sus tarjetas se despliegan.
// La tarea o subtarea en foco (la tienda del foco) lleva borde violeta e
// insignia "En foco"; su tarjeta sube a lo alto de la columna y, si el foco es
// una subtarea, se despliega.
const props = defineProps<{
  tareas: Tarea[]
  grupos: GrupoEstados[]
  cargandoGrupos?: boolean
  personasResaltadas?: string[]
  busqueda?: string
}>()
const idGrupo = defineModel<number | null>('idGrupo', { required: true })
const emit = defineEmits<{
  verDetalle: [id: number]
  anadirTarea: [idGrupo: number, idEstado: number]
}>()

const tienda = useTiendaTareas()
const tiendaFoco = useTiendaFoco()

// Si el grupo recordado ya no existe, se usa el primero.
const grupoActivo = computed<GrupoEstados | null>(
  () => props.grupos.find((grupo) => grupo.id === idGrupo.value) ?? props.grupos[0] ?? null,
)

// --- Todos los grupos ---------------------------------------------------------
// «Todos los grupos» (al final del selector) apila un carril horizontal por
// grupo de estados, cada uno con sus columnas y plegable. Se recuerda en este
// navegador, igual que los carriles plegados (por id de grupo); `idGrupo`
// conserva el último grupo elegido, que es el que proponen las altas.
const TODOS = 'todos'
const CLAVE_TODOS = 'gestor-tareas:tablero-todos-los-grupos'
const CLAVE_GRUPOS_PLEGADOS = 'gestor-tareas:grupos-plegados-tablero'

function leerTodos(): boolean {
  try {
    return localStorage.getItem(CLAVE_TODOS) === 'true'
  } catch {
    return false
  }
}

function leerGruposPlegados(): Set<number> {
  try {
    const guardado: unknown = JSON.parse(localStorage.getItem(CLAVE_GRUPOS_PLEGADOS) ?? '[]')
    if (!Array.isArray(guardado)) return new Set()
    return new Set(guardado.filter((id): id is number => Number.isInteger(id)))
  } catch {
    return new Set()
  }
}

const todosLosGrupos = ref(leerTodos())
const gruposPlegados = ref(leerGruposPlegados())

watch(todosLosGrupos, (activo) => {
  try {
    localStorage.setItem(CLAVE_TODOS, String(activo))
  } catch {
    // Sin almacenamiento la elección dura la sesión.
  }
})

function grupoPlegado(grupo: GrupoEstados): boolean {
  return todosLosGrupos.value && gruposPlegados.value.has(grupo.id)
}

function alternarGrupo(grupo: GrupoEstados): void {
  if (gruposPlegados.value.has(grupo.id)) gruposPlegados.value.delete(grupo.id)
  else gruposPlegados.value.add(grupo.id)
  try {
    localStorage.setItem(CLAVE_GRUPOS_PLEGADOS, JSON.stringify([...gruposPlegados.value]))
  } catch {
    // Sin almacenamiento los carriles plegados duran la sesión.
  }
}

const seleccionGrupo = computed<number | typeof TODOS | null>({
  get: () => (todosLosGrupos.value ? TODOS : (grupoActivo.value?.id ?? null)),
  set: (valor) => {
    todosLosGrupos.value = valor === TODOS
    if (valor !== TODOS) idGrupo.value = valor
  },
})

// Grupos que se pintan: todos o solo el elegido.
const gruposVisibles = computed<GrupoEstados[]>(() =>
  todosLosGrupos.value ? props.grupos : grupoActivo.value ? [grupoActivo.value] : [],
)

function tareasDe(grupo: GrupoEstados): Tarea[] {
  return props.tareas.filter((tarea) => tarea.grupo_estados?.id === grupo.id)
}

const tareasDelGrupo = computed(() => gruposVisibles.value.flatMap(tareasDe))

// Grupo al que pertenece un estado (los ids de estado son únicos).
function grupoDeEstado(estado: EstadoGrupo): GrupoEstados | undefined {
  return props.grupos.find((grupo) => grupo.estados.some((e) => e.id === estado.id))
}

function grupoDeTarea(tarea: Tarea): GrupoEstados | undefined {
  return props.grupos.find((grupo) => grupo.id === tarea.grupo_estados?.id)
}

// Las tareas sin grupo de estados no caben en ningún tablero: se avisa de
// cuántas de las que llegan (ya filtradas) quedan fuera y se pueden ver en una
// ventana modal; pulsar una la cierra y abre su detalle.
const tareasSinGrupo = computed(() => props.tareas.filter((t) => !t.grupo_estados))
const numeroSinGrupo = computed(() => tareasSinGrupo.value.length)
const modalSinGrupoAbierto = ref(false)

function abrirDesdeSinGrupo(id: number): void {
  modalSinGrupoAbierto.value = false
  emit('verDetalle', id)
}

// --- Orden de las tarjetas ---------------------------------------------------
// Orden visual de cada columna, solo en este navegador: no cambia la tarea.
// Por estado, la lista de ids en el orden elegido; las tarjetas que no están
// en ella van detrás, en el orden en que llegan.
const CLAVE_ORDEN = 'gestor-tareas:orden-tablero'
type OrdenTablero = Record<string, number[]>

function leerOrden(): OrdenTablero {
  try {
    const guardado: unknown = JSON.parse(localStorage.getItem(CLAVE_ORDEN) ?? '{}')
    if (!guardado || typeof guardado !== 'object' || Array.isArray(guardado)) return {}
    const orden: OrdenTablero = {}
    for (const [estado, ids] of Object.entries(guardado)) {
      if (Array.isArray(ids)) orden[estado] = ids.filter((id) => Number.isInteger(id))
    }
    return orden
  } catch {
    return {}
  }
}

const orden = ref<OrdenTablero>(leerOrden())

function guardarOrden(): void {
  try {
    localStorage.setItem(CLAVE_ORDEN, JSON.stringify(orden.value))
  } catch {
    // Sin almacenamiento (p. ej. navegación privada) el orden dura la sesión.
  }
}

// Modo de orden del tablero: por vencimiento (predeterminado; la que vence
// antes arriba, las que no tienen fecha al final, y se recoloca sola cuando
// cambia la fecha) o manual (el orden guardado arriba). Se recuerda en este
// navegador.
type ModoOrden = 'vencimiento' | 'manual'
const CLAVE_MODO_ORDEN = 'gestor-tareas:modo-orden-tablero'

function leerModoOrden(): ModoOrden {
  try {
    return localStorage.getItem(CLAVE_MODO_ORDEN) === 'manual' ? 'manual' : 'vencimiento'
  } catch {
    return 'vencimiento'
  }
}

const modoOrden = ref<ModoOrden>(leerModoOrden())

watch(modoOrden, (modo) => {
  try {
    localStorage.setItem(CLAVE_MODO_ORDEN, modo)
  } catch {
    // Sin almacenamiento el modo dura la sesión.
  }
})

function instanteVencimiento(tarea: Tarea): number {
  if (!tarea.fecha_vencimiento) return Number.POSITIVE_INFINITY
  const instante = isoAFechaLocal(tarea.fecha_vencimiento)?.getTime()
  return instante === undefined || Number.isNaN(instante) ? Number.POSITIVE_INFINITY : instante
}

function tareasEn(estado: EstadoGrupo): Tarea[] {
  return primeroLaDelFoco(ordenarColumna(estado))
}

function ordenarColumna(estado: EstadoGrupo): Tarea[] {
  const enColumna = tareasDelGrupo.value.filter((tarea) => tarea.estado?.id === estado.id)
  if (modoOrden.value === 'vencimiento') {
    // `sort` es estable: a igual fecha se mantiene el orden en que llegan.
    return enColumna.sort((a, b) => {
      const diferencia = instanteVencimiento(a) - instanteVencimiento(b)
      return Number.isNaN(diferencia) ? 0 : diferencia
    })
  }
  const ids = orden.value[estado.id] ?? []
  const posicion = (tarea: Tarea) => {
    const indice = ids.indexOf(tarea.id)
    return indice === -1 ? Number.POSITIVE_INFINITY : indice
  }
  return enColumna.sort((a, b) => posicion(a) - posicion(b))
}

// La tarjeta en foco (la tarea o una de sus subtareas) va la primera; las
// demás conservan su orden.
function primeroLaDelFoco(tareas: Tarea[]): Tarea[] {
  const indice = tareas.findIndex((tarea) => tiendaFoco.tareaContieneFoco(tarea.id))
  if (indice <= 0) return tareas
  return [tareas[indice]!, ...tareas.slice(0, indice), ...tareas.slice(indice + 1)]
}

// Coloca la tarea en la posición `indice` de las tarjetas visibles de la
// columna (contadas sin ella). Las ocultas por los filtros conservan su orden
// detrás de las visibles.
function colocar(tarea: Tarea, estado: EstadoGrupo, indice: number): void {
  const visibles = tareasEn(estado)
    .filter((t) => t.id !== tarea.id)
    .map((t) => t.id)
  visibles.splice(Math.max(0, Math.min(indice, visibles.length)), 0, tarea.id)
  const ocultas = (orden.value[estado.id] ?? []).filter((id) => !visibles.includes(id))
  const nuevo: OrdenTablero = {}
  for (const [clave, ids] of Object.entries(orden.value)) {
    nuevo[clave] = ids.filter((id) => id !== tarea.id)
  }
  nuevo[estado.id] = [...visibles, ...ocultas]
  orden.value = nuevo
  guardarOrden()
}

// --- Tarjetas por fila ---------------------------------------------------------
// Cada estado puede mostrar 1 tarjeta por fila (por defecto) o 2, para ver más
// tareas a la vez. Se recuerda en este navegador; un valor no válido vale 1.
const CLAVE_TARJETAS_POR_FILA = 'gestor-tareas:tarjetas-por-fila-tablero'
const OPCIONES_TARJETAS_POR_FILA = [1, 2] as const
type TarjetasPorFila = (typeof OPCIONES_TARJETAS_POR_FILA)[number]

function leerTarjetasPorFila(): TarjetasPorFila {
  try {
    return localStorage.getItem(CLAVE_TARJETAS_POR_FILA) === '2' ? 2 : 1
  } catch {
    return 1
  }
}

const tarjetasPorFila = ref<TarjetasPorFila>(leerTarjetasPorFila())

watch(tarjetasPorFila, (valor) => {
  try {
    localStorage.setItem(CLAVE_TARJETAS_POR_FILA, String(valor))
  } catch {
    // Sin almacenamiento la elección dura la sesión.
  }
})

// --- Agrupar por subestado ---------------------------------------------------
// Con "Agrupar por subestado", las tarjetas de cada columna (en su orden) se
// reparten en bloques plegables por subestado. "Mover a…" solo cambia su
// estado; al arrastrarla, soltarla sobre un bloque (su cabecera o sus
// tarjetas) le pone también ese subestado ("Sin subestado" se lo quita), y
// soltarla fuera de los bloques solo cambia su estado. Se recuerda en este navegador si se agrupa y qué bloques están
// plegados, por columna (`<id del estado>:<clave del grupo>`).
const CLAVE_AGRUPAR = 'gestor-tareas:agrupar-subestado-tablero'
const CLAVE_PLEGADOS = 'gestor-tareas:subestados-plegados-tablero'

function leerAgrupar(): boolean {
  try {
    return localStorage.getItem(CLAVE_AGRUPAR) === 'true'
  } catch {
    return false
  }
}

function leerPlegados(): Set<string> {
  try {
    const guardado: unknown = JSON.parse(localStorage.getItem(CLAVE_PLEGADOS) ?? '[]')
    if (!Array.isArray(guardado)) return new Set()
    return new Set(guardado.filter((clave): clave is string => typeof clave === 'string'))
  } catch {
    return new Set()
  }
}

const agrupar = ref(leerAgrupar())
const plegados = ref(leerPlegados())

watch(agrupar, (activo) => {
  try {
    localStorage.setItem(CLAVE_AGRUPAR, String(activo))
  } catch {
    // Sin almacenamiento la agrupación dura la sesión.
  }
})

function guardarPlegados(): void {
  try {
    localStorage.setItem(CLAVE_PLEGADOS, JSON.stringify([...plegados.value]))
  } catch {
    // Sin almacenamiento los bloques plegados duran la sesión.
  }
}

interface BloqueColumna {
  clave: string
  /** Nombre del subestado; `null` en "Sin subestado" o si no se agrupa. */
  subestado: string | null
  tareas: Tarea[]
}

// Sin agrupar, la columna es un único bloque con todas sus tarjetas.
function bloquesDe(estado: EstadoGrupo): BloqueColumna[] {
  const tareas = tareasEn(estado)
  if (!agrupar.value) return [{ clave: '', subestado: null, tareas }]
  // El bloque con la tarjeta en foco va el primero, como la tarjeta en su bloque.
  return adelantarGrupoDe(agruparPorSubestado(tareas), (tarea) =>
    tiendaFoco.tareaContieneFoco(tarea.id),
  )
}

function clavePlegado(estado: EstadoGrupo, bloque: BloqueColumna): string {
  return `${estado.id}:${bloque.clave}`
}

function estaPlegado(estado: EstadoGrupo, bloque: BloqueColumna): boolean {
  return agrupar.value && plegados.value.has(clavePlegado(estado, bloque))
}

function alternarBloque(estado: EstadoGrupo, bloque: BloqueColumna): void {
  const clave = clavePlegado(estado, bloque)
  if (plegados.value.has(clave)) plegados.value.delete(clave)
  else plegados.value.add(clave)
  guardarPlegados()
}

// El botón de la cabecera del carril contrae todos sus grupos de subestado si
// alguno está desplegado y, si están todos contraídos, los expande todos.
function carrilContraido(estado: EstadoGrupo): boolean {
  return bloquesDe(estado).every((bloque) => estaPlegado(estado, bloque))
}

function alternarCarril(estado: EstadoGrupo): void {
  const expandir = carrilContraido(estado)
  for (const bloque of bloquesDe(estado)) {
    const clave = clavePlegado(estado, bloque)
    if (expandir) plegados.value.delete(clave)
    else plegados.value.add(clave)
  }
  guardarPlegados()
}

function etiquetaCarril(estado: EstadoGrupo): string {
  return `${carrilContraido(estado) ? 'Expandir' : 'Contraer'} todos los subestados de ${estado.nombre}`
}

function idBloque(estado: EstadoGrupo, indice: number): string {
  return `bloque-tablero-${estado.id}-${indice}`
}

function nombreBloque(bloque: BloqueColumna): string {
  return bloque.subestado ?? 'Sin subestado'
}

function etiquetaLista(estado: EstadoGrupo, bloque: BloqueColumna): string {
  return agrupar.value
    ? `Tareas en ${estado.nombre}: ${nombreBloque(bloque)}`
    : `Tareas en ${estado.nombre}`
}

// Bloque de la columna en el que está la tarjeta.
function bloqueDe(tarea: Tarea, estado: EstadoGrupo): BloqueColumna | undefined {
  return bloquesDe(estado).find((bloque) => bloque.tareas.some((t) => t.id === tarea.id))
}

// Despliega el bloque de la tarjeta en su columna, para que reciba el foco
// tras moverla (aunque el tablero aún no la muestre allí).
function desplegarBloqueDe(tarea: Tarea): void {
  const estado = estadoDe(tarea)
  const [bloque] = agruparPorSubestado([tarea])
  if (!estado || !bloque || !estaPlegado(estado, bloque)) return
  plegados.value.delete(clavePlegado(estado, bloque))
  guardarPlegados()
}

function estadoDe(tarea: Tarea): EstadoGrupo | undefined {
  return grupoDeTarea(tarea)?.estados.find((estado) => estado.id === tarea.estado?.id)
}

// Tarjetas entre las que "Subir"/"Bajar" mueven la tarea: su bloque (toda la
// columna si no se agrupa).
function vecinas(tarea: Tarea): Tarea[] {
  const estado = estadoDe(tarea)
  return (estado && bloqueDe(tarea, estado)?.tareas) ?? []
}

function posicionEnBloque(tarea: Tarea): number {
  return vecinas(tarea).findIndex((t) => t.id === tarea.id)
}

function puedeBajar(tarea: Tarea): boolean {
  const posicion = posicionEnBloque(tarea)
  return posicion !== -1 && posicion < vecinas(tarea).length - 1
}

function anunciarPosicion(tarea: Tarea, estado: EstadoGrupo): void {
  const bloque = agrupar.value ? bloqueDe(tarea, estado) : undefined
  if (bloque) {
    const posicion = bloque.tareas.findIndex((t) => t.id === tarea.id) + 1
    anuncio.value = `${tarea.nombre} en la posición ${posicion} de ${nombreBloque(bloque)} en ${estado.nombre}`
    return
  }
  const posicion = tareasEn(estado).findIndex((t) => t.id === tarea.id) + 1
  anuncio.value = `${tarea.nombre} en la posición ${posicion} de ${estado.nombre}`
}

function otrosEstados(tarea: Tarea): EstadoGrupo[] {
  return (grupoDeTarea(tarea)?.estados ?? []).filter((estado) => estado.id !== tarea.estado?.id)
}

function colorDe(estado: EstadoGrupo): ColorEstadoTablero {
  const estados = grupoDeEstado(estado)?.estados ?? []
  return colorEstadoTablero(
    estados.findIndex((e) => e.id === estado.id),
    estados.length,
  )
}

function estadosBarra(grupo: GrupoEstados) {
  return grupo.estados.map((estado) => ({
    id: estado.id,
    nombre: estado.nombre,
    cantidad: tareasEn(estado).length,
    relleno: colorDe(estado).relleno,
  }))
}

function textoTareas(total: number): string {
  return total === 1 ? '1 tarea' : `${total} tareas`
}

function idBotonMover(tarea: Tarea): string {
  return `mover-tarea-${tarea.id}`
}

// --- Mover -----------------------------------------------------------------
const idMenuAbierto = ref<number | null>(null)
const anuncio = ref('')
// Mientras se mueve una tarjeta, el menú no devuelve el foco a su botón: la
// tarjeta cambia de columna y el foco se lleva al botón de la tarjeta nueva.
let moviendo = false

function alCambiarMenu(tarea: Tarea, abierto: boolean): void {
  idMenuAbierto.value = abierto ? tarea.id : null
}

function alDevolverFocoMenu(evento: Event): void {
  if (moviendo) evento.preventDefault()
}

// Sube o baja la tarjeta una posición en su bloque (su columna si no se
// agrupa), desde "Mover a…": ocupa el sitio de la vecina en la columna.
async function desplazar(tarea: Tarea, paso: -1 | 1): Promise<void> {
  const estado = estadoDe(tarea)
  const vecina = vecinas(tarea)[posicionEnBloque(tarea) + paso]
  if (!estado || !vecina) return
  moviendo = true
  idMenuAbierto.value = null
  anuncio.value = ''
  colocar(
    tarea,
    estado,
    tareasEn(estado).findIndex((t) => t.id === vecina.id),
  )
  await nextTick()
  anunciarPosicion(tarea, estado)
  document.getElementById(idBotonMover(tarea))?.focus()
  moviendo = false
}

// Lleva la tarjeta a `estado` (si es otro) y, si se indica `subestado`, le
// pone ese subestado (`null` lo quita). Si falla el estado no se intenta el
// subestado; el error lo muestra la vista.
async function mover(
  tarea: Tarea,
  estado: EstadoGrupo,
  indice?: number,
  subestado?: string | null,
): Promise<void> {
  moviendo = true
  idMenuAbierto.value = null
  anuncio.value = ''
  const cambiaEstado = tarea.estado?.id !== estado.id
  const correcto = !cambiaEstado || (await tienda.cambiarEstadoTarea(tarea.id, estado.id))
  const conSubestado =
    correcto && subestado !== undefined && (await tienda.cambiarSubestadoTarea(tarea.id, subestado))
  if (correcto && (cambiaEstado || conSubestado)) {
    if (indice !== undefined) colocar(tarea, estado, indice)
    const destinos = [
      ...(cambiaEstado ? [estado.nombre] : []),
      ...(conSubestado ? [subestado ?? 'Sin subestado'] : []),
    ]
    anuncio.value = `${tarea.nombre} movida a ${destinos.join(', ')}`
  }
  // La tarea ya llega recolocada desde la tienda; si su bloque está plegado se
  // despliega para que su "Mover a…" pueda recibir el foco.
  const actual = tienda.tareas.find((t) => t.id === tarea.id) ?? tarea
  desplegarBloqueDe(actual)
  await nextTick()
  // Tanto si se movió como si no, el foco queda en "Mover a…" de la tarjeta.
  document.getElementById(idBotonMover(tarea))?.focus()
  moviendo = false
}

// --- Subtareas bajo la tarjeta -------------------------------------------
// Se pueden desplegar las de varias tarjetas a la vez. El alta rápida (solo
// el nombre) es de una en una; tras guardar sigue abierta y vacía para
// encadenar otra. Los fallos de la API quedan en `tienda.error`, que muestra
// la vista.
const idsDesplegadas = ref(new Set<number>())
const idAltaAbierta = ref<number | null>(null)
const nombreNueva = ref('')
// Fecha de vencimiento opcional de la subtarea nueva (`dd/mm/aaaa hh:mm:ss`).
const vencimientoNueva = ref('')
const errorNueva = ref<string | null>(null)
const guardandoNueva = ref(false)

// --- Árbol de tareas relacionadas ------------------------------------------
// Junto a "Hibernar", el número de tareas relacionadas despliega bajo la
// tarjeta un árbol como el de las subtareas. Salen del almacén de tareas, así
// que aparecen aunque sean de otro grupo o el filtro las oculte; pulsar una
// abre su detalle.
const idsRelacionadasDesplegadas = ref(new Set<number>())

function idPanelRelacionadas(tarea: Tarea): string {
  return `relacionadas-tablero-${tarea.id}`
}

function relacionadasDe(tarea: Tarea): Tarea[] {
  return tarea.vinculadas
    .map((id) => tienda.tareas.find((otra) => otra.id === id))
    .filter((otra): otra is Tarea => otra !== undefined)
}

function alternarRelacionadas(tarea: Tarea): void {
  const ids = idsRelacionadasDesplegadas.value
  if (ids.has(tarea.id)) ids.delete(tarea.id)
  else ids.add(tarea.id)
}

function idPanelSubtareas(tarea: Tarea): string {
  return `subtareas-tablero-${tarea.id}`
}

function idCampoSubtarea(tarea: Tarea): string {
  return `nombre-subtarea-tablero-${tarea.id}`
}

function idBotonAgregar(tarea: Tarea): string {
  return `agregar-subtarea-tablero-${tarea.id}`
}

// --- Resaltar a las personas filtradas ------------------------------------
const CLASES_RESALTADA =
  'border-amber-400 bg-amber-50 ring-2 ring-amber-400 dark:border-amber-500 dark:bg-amber-950 dark:ring-amber-500'

function estaResaltada(asignados: (string | null)[]): boolean {
  const personas = props.personasResaltadas ?? []
  return asignados.some((persona) => persona !== null && personas.includes(persona))
}

function tareaResaltada(tarea: Tarea): boolean {
  return estaResaltada(tarea.asignados)
}

function subtareaResaltada(subtarea: Subtarea): boolean {
  return estaResaltada([subtarea.asignado])
}

// Subtareas cuyo nombre coincide con el buscador: se marcan igual que las de
// las personas filtradas.
function subtareaCoincide(subtarea: Subtarea): boolean {
  return coincideBusqueda(subtarea.nombre, props.busqueda ?? '')
}

// --- Tarea en foco -------------------------------------------------------------
// Violeta, para no confundirse con el ámbar del filtro de personas.
const CLASES_FOCO =
  'border-violet-500 bg-violet-50 ring-2 ring-violet-500 dark:border-violet-400 dark:bg-violet-950 dark:ring-violet-400'

function clasesTarjeta(tarea: Tarea): string {
  if (tiendaFoco.esTareaEnFoco(tarea.id)) return CLASES_FOCO
  if (tareaResaltada(tarea)) return CLASES_RESALTADA
  // Las completadas se atenúan con un fondo apagado (no con opacidad, que
  // bajaría el contraste del texto).
  return tarea.completada ? 'bg-muted/50' : 'bg-card'
}

// Comentarios, foco e hibernar no aportan información en reposo: en
// dispositivos con ratón se ocultan hasta pasarlo por la tarjeta o enfocarla
// con el teclado. Ocultas del todo (no atenuadas) para no bajar el contraste.
// Con la tarea en foco o hibernada se quedan a la vista: muestran su estado.
const CLASE_ACCIONES_DISCRETAS =
  'inline-flex items-center gap-1 transition-opacity [@media(hover:hover)]:opacity-0 group-hover/tarjeta:opacity-100 group-focus-within/tarjeta:opacity-100'
function clasesAccionesDiscretas(tarea: Tarea): string {
  return tiendaFoco.esTareaEnFoco(tarea.id) || estaHibernada(tarea)
    ? 'inline-flex items-center gap-1'
    : CLASE_ACCIONES_DISCRETAS
}

function clasesSubtarea(subtarea: Subtarea): string {
  if (tiendaFoco.esSubtareaEnFoco(subtarea.id)) return CLASES_FOCO
  return subtareaResaltada(subtarea) || subtareaCoincide(subtarea) ? CLASES_RESALTADA : 'bg-card'
}

// Las tarjetas desplegadas por el filtro, por la búsqueda o por tener la subtarea en foco se
// pliegan cuando dejan de estarlo; las que se desplegaron a mano se quedan como
// estaban. También se pueden plegar a mano. La búsqueda solo despliega la
// tarjeta cuando la tarea aparece gracias a una subtarea (su nombre no
// coincide): si no, una palabra común desplegaría todas.
function despliegaPorBusqueda(tarea: Tarea): boolean {
  return (
    !coincideBusqueda(tarea.nombre, props.busqueda ?? '') && tarea.subtareas.some(subtareaCoincide)
  )
}

const idsDesplegadasSolas = computed(() => {
  const ids = new Set(
    props.tareas
      .filter((tarea) => tarea.subtareas.some(subtareaResaltada) || despliegaPorBusqueda(tarea))
      .map((t) => t.id),
  )
  const foco = tiendaFoco.foco
  if (foco && foco.subtarea_id !== null) ids.add(foco.tarea_id)
  return ids
})
watch(
  idsDesplegadasSolas,
  (actuales, anteriores) => {
    for (const id of anteriores ?? []) {
      if (!actuales.has(id)) idsDesplegadas.value.delete(id)
    }
    for (const id of actuales) {
      if (!anteriores?.has(id)) idsDesplegadas.value.add(id)
    }
  },
  { immediate: true },
)

function alternarSubtareas(tarea: Tarea): void {
  if (idsDesplegadas.value.has(tarea.id)) {
    idsDesplegadas.value.delete(tarea.id)
    if (idAltaAbierta.value === tarea.id) idAltaAbierta.value = null
  } else {
    idsDesplegadas.value.add(tarea.id)
  }
}

async function enfocarCampoSubtarea(tarea: Tarea): Promise<void> {
  await nextTick()
  document.getElementById(idCampoSubtarea(tarea))?.focus()
}

async function abrirAltaSubtarea(tarea: Tarea): Promise<void> {
  nombreNueva.value = ''
  vencimientoNueva.value = ''
  errorNueva.value = null
  idAltaAbierta.value = tarea.id
  await enfocarCampoSubtarea(tarea)
}

async function cancelarAltaSubtarea(tarea: Tarea): Promise<void> {
  idAltaAbierta.value = null
  errorNueva.value = null
  await nextTick()
  document.getElementById(idBotonAgregar(tarea))?.focus()
}

async function guardarSubtarea(tarea: Tarea): Promise<void> {
  if (guardandoNueva.value) return
  const resultado = validarNombreSubtarea(nombreNueva.value)
  if ('error' in resultado) {
    errorNueva.value = resultado.error
    return
  }
  const datos: DatosSubtarea = { nombre: resultado.nombre }
  if (vencimientoNueva.value.trim() !== '') {
    const vencimiento = aFechaHoraIso(vencimientoNueva.value)
    if (vencimiento === null) {
      errorNueva.value = ERROR_FECHA_VENCIMIENTO
      return
    }
    datos.fecha_vencimiento = vencimiento
  }
  errorNueva.value = null
  guardandoNueva.value = true
  try {
    // Si falla se conserva lo escrito.
    if (await tienda.crearSubtarea(tarea.id, datos)) {
      nombreNueva.value = ''
      vencimientoNueva.value = ''
      await enfocarCampoSubtarea(tarea)
    }
  } finally {
    guardandoNueva.value = false
  }
}

// --- Arrastrar y soltar ------------------------------------------------------
const idArrastrada = ref<number | null>(null)
const idColumnaDestino = ref<number | null>(null)
// Clave del bloque de subestado de esa columna sobre el que se arrastra, o
// `null` fuera de los bloques (o sin agrupar).
const claveBloqueDestino = ref<string | null>(null)

// Bloque de subestado que hay bajo el evento: el elemento marcado con
// `data-bloque-subestado` más cercano (cabecera o lista del bloque).
function claveBloqueDelEvento(evento: DragEvent): string | null {
  if (!agrupar.value || !(evento.target instanceof Element)) return null
  return (
    evento.target.closest('[data-bloque-subestado]')?.getAttribute('data-bloque-subestado') ?? null
  )
}

function esBloqueDestino(estado: EstadoGrupo, bloque: BloqueColumna): boolean {
  return (
    idArrastrada.value !== null &&
    idColumnaDestino.value === estado.id &&
    claveBloqueDestino.value === bloque.clave
  )
}
// Tarjeta sobre la que se está arrastrando y si se soltaría encima o debajo.
const insercion = ref<{ idTarea: number; lado: 'antes' | 'despues' } | null>(null)

function alArrastrarSobreTarjeta(evento: DragEvent, tarea: Tarea): void {
  if (idArrastrada.value === null) return
  if (modoOrden.value !== 'manual' || tarea.id === idArrastrada.value) {
    insercion.value = null
    return
  }
  const caja = (evento.currentTarget as HTMLElement).getBoundingClientRect()
  const lado = evento.clientY < caja.top + caja.height / 2 ? 'antes' : 'despues'
  insercion.value = { idTarea: tarea.id, lado }
}

function ladoInsercion(tarea: Tarea): 'antes' | 'despues' | undefined {
  return insercion.value?.idTarea === tarea.id ? insercion.value.lado : undefined
}

// Posición donde quedaría la tarjeta arrastrada, contada sin ella; al final
// si se suelta en la columna fuera de las tarjetas.
function indiceDestino(estado: EstadoGrupo): number {
  const otras = tareasEn(estado).filter((t) => t.id !== idArrastrada.value)
  const objetivo = insercion.value
  const indice = objetivo ? otras.findIndex((t) => t.id === objetivo.idTarea) : -1
  if (!objetivo || indice === -1) return otras.length
  return objetivo.lado === 'antes' ? indice : indice + 1
}

function alEmpezarArrastre(evento: DragEvent, tarea: Tarea): void {
  idArrastrada.value = tarea.id
  if (evento.dataTransfer) {
    evento.dataTransfer.effectAllowed = 'move'
    evento.dataTransfer.setData('text/plain', String(tarea.id))
  }
}

// Con «Todos los grupos», una tarjeta solo se suelta en las columnas de su
// grupo: pasar a otro grupo se hace desde el detalle de la tarea.
function arrastradaCabeEn(estado: EstadoGrupo): boolean {
  const tarea = tareasDelGrupo.value.find((t) => t.id === idArrastrada.value)
  return tarea !== undefined && grupoDeEstado(estado)?.id === tarea.grupo_estados?.id
}

function alArrastrarSobre(evento: DragEvent, estado: EstadoGrupo): void {
  if (idArrastrada.value === null || !arrastradaCabeEn(estado)) return
  evento.preventDefault()
  if (evento.dataTransfer) evento.dataTransfer.dropEffect = 'move'
  idColumnaDestino.value = estado.id
  claveBloqueDestino.value = claveBloqueDelEvento(evento)
}

function alSalirDeColumna(evento: DragEvent, estado: EstadoGrupo): void {
  // Pasar sobre una tarjeta de la misma columna también lanza `dragleave`.
  const destino = evento.relatedTarget as Node | null
  if (destino && (evento.currentTarget as HTMLElement).contains(destino)) return
  if (idColumnaDestino.value === estado.id) {
    idColumnaDestino.value = null
    claveBloqueDestino.value = null
    insercion.value = null
  }
}

function alSoltar(evento: DragEvent, estado: EstadoGrupo): void {
  evento.preventDefault()
  const tarea = tareasDelGrupo.value.find((t) => t.id === idArrastrada.value)
  const cabe = arrastradaCabeEn(estado)
  const indice = indiceDestino(estado)
  const claveBloque = claveBloqueDelEvento(evento)
  terminarArrastre()
  if (!tarea || !cabe) return
  const manual = modoOrden.value === 'manual'
  // Soltada sobre un bloque de otro subestado, se le pone ese subestado.
  const bloque = bloquesDe(estado).find((b) => b.clave === claveBloque)
  const subestado =
    bloque && bloque.subestado !== (tarea.subestado ?? null) ? bloque.subestado : undefined
  if (tarea.estado?.id !== estado.id || subestado !== undefined) {
    void mover(tarea, estado, manual ? indice : undefined, subestado)
    return
  }
  // Por vencimiento el orden de la columna no se elige a mano.
  if (!manual) return
  colocar(tarea, estado, indice)
  anunciarPosicion(tarea, estado)
}

function terminarArrastre(): void {
  idArrastrada.value = null
  idColumnaDestino.value = null
  claveBloqueDestino.value = null
  insercion.value = null
}
</script>

<template>
  <div class="mt-4 flex min-w-0 flex-col gap-4">
    <p
      v-if="!props.cargandoGrupos && props.grupos.length === 0"
      class="text-muted-foreground text-sm"
    >
      Todavía no hay grupos de estados.
      <RouterLink to="/ajustes/grupos-estados" class="text-primary underline underline-offset-4"
        >Crea un grupo de estados en Ajustes</RouterLink
      >
      para ver las tareas en el tablero.
    </p>

    <template v-else-if="grupoActivo">
      <div class="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div class="flex w-full max-w-xs flex-col gap-1.5">
          <Label for="tablero-grupo">Grupo del tablero</Label>
          <select
            id="tablero-grupo"
            v-model="seleccionGrupo"
            class="border-input dark:bg-input/30 bg-background focus-visible:border-ring focus-visible:ring-ring/50 h-9 w-full rounded-md border px-3 py-1 text-base shadow-xs outline-none focus-visible:ring-[3px] md:text-sm"
          >
            <option v-for="grupo in props.grupos" :key="grupo.id" :value="grupo.id">
              {{ grupo.nombre }}
            </option>
            <option :value="TODOS">Todos los grupos</option>
          </select>
        </div>
        <div class="flex w-full max-w-xs flex-col gap-1.5">
          <Label for="tablero-orden">Orden del tablero</Label>
          <select
            id="tablero-orden"
            v-model="modoOrden"
            class="border-input dark:bg-input/30 bg-background focus-visible:border-ring focus-visible:ring-ring/50 h-9 w-full rounded-md border px-3 py-1 text-base shadow-xs outline-none focus-visible:ring-[3px] md:text-sm"
          >
            <option value="vencimiento">Por vencimiento</option>
            <option value="manual">Manual</option>
          </select>
        </div>
        <!-- Como en la lista: relleno cuando está activo y el mismo icono. -->
        <Button
          type="button"
          :variant="agrupar ? 'default' : 'outline'"
          :aria-pressed="agrupar"
          @click="agrupar = !agrupar"
        >
          <Layers aria-hidden="true" />
          Agrupar por subestado
        </Button>
        <div class="flex flex-col gap-1.5">
          <span id="tablero-tarjetas-por-fila" class="text-sm leading-none font-medium select-none"
            >Tarjetas por fila</span
          >
          <!-- Control segmentado con radios nativos: el radio, transparente, cubre
               cada opción para que el clic y el teclado sigan siendo los del radio. -->
          <div
            role="radiogroup"
            aria-labelledby="tablero-tarjetas-por-fila"
            class="bg-muted inline-flex rounded-md border p-0.5"
          >
            <div v-for="opcion in OPCIONES_TARJETAS_POR_FILA" :key="opcion" class="relative">
              <input
                :id="`tablero-tarjetas-por-fila-${opcion}`"
                v-model="tarjetasPorFila"
                type="radio"
                name="tablero-tarjetas-por-fila"
                :value="opcion"
                class="peer absolute inset-0 z-10 cursor-pointer opacity-0"
              />
              <Label
                :for="`tablero-tarjetas-por-fila-${opcion}`"
                class="text-muted-foreground peer-checked:bg-background peer-checked:text-foreground peer-focus-visible:ring-ring/50 flex h-8 min-w-10 items-center justify-center rounded-sm px-3 font-normal peer-checked:shadow-sm peer-focus-visible:ring-[3px]"
                >{{ opcion }}</Label
              >
            </div>
          </div>
        </div>
        <div
          v-if="!todosLosGrupos && grupoActivo.estados.length > 0"
          class="flex w-full flex-col gap-1.5 sm:w-64"
        >
          <span id="tablero-reparto-estados" class="text-sm leading-none font-medium select-none"
            >Tareas por estado</span
          >
          <BarraEstados :estados="estadosBarra(grupoActivo)" :titulo="grupoActivo.nombre" />
        </div>
      </div>

      <Alerta v-if="numeroSinGrupo > 0" variant="aviso" data-aviso-sin-grupo>
        <TriangleAlert aria-hidden="true" />
        <div class="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <p class="font-medium">
            {{
              numeroSinGrupo === 1
                ? '1 tarea no se ve en el tablero porque no tiene grupo de estados.'
                : `${numeroSinGrupo} tareas no se ven en el tablero porque no tienen grupo de estados.`
            }}
          </p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            aria-haspopup="dialog"
            @click="modalSinGrupoAbierto = true"
          >
            {{ numeroSinGrupo === 1 ? 'Ver tarea' : 'Ver tareas' }}
          </Button>
        </div>
      </Alerta>

      <Dialog v-model:open="modalSinGrupoAbierto">
        <DialogContent class="max-h-[80vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>Tareas sin grupo de estados</DialogTitle>
            <DialogDescription>
              No se ven en el tablero. Ábrelas para asignarles un grupo de estados.
            </DialogDescription>
          </DialogHeader>
          <ul aria-label="Tareas sin grupo de estados" class="grid gap-1">
            <li v-for="tarea in tareasSinGrupo" :key="tarea.id">
              <button
                type="button"
                :class="[
                  'hover:bg-accent focus-visible:ring-ring/50 w-full rounded-md px-2 py-1.5 text-left text-sm outline-none [overflow-wrap:anywhere] focus-visible:ring-[3px]',
                  tarea.completada && 'line-through',
                ]"
                :aria-label="`Abrir la tarea ${tarea.nombre}`"
                @click="abrirDesdeSinGrupo(tarea.id)"
              >
                {{ tarea.nombre }}
              </button>
            </li>
          </ul>
        </DialogContent>
      </Dialog>

      <!-- Con «Todos los grupos», cada grupo va en su carril plegable; con uno
           solo, el contenedor es neutro y el tablero se ve como siempre. -->
      <component
        :is="todosLosGrupos ? 'section' : 'div'"
        v-for="grupo in gruposVisibles"
        :key="grupo.id"
        :data-carril-grupo="todosLosGrupos ? '' : undefined"
        :aria-label="todosLosGrupos ? `Grupo ${grupo.nombre}` : undefined"
        :class="
          todosLosGrupos
            ? 'bg-card flex min-w-0 flex-col gap-3 rounded-lg border p-3 shadow-xs'
            : 'flex min-w-0 flex-col gap-4'
        "
      >
        <div
          v-if="todosLosGrupos"
          class="flex flex-wrap items-center justify-between gap-x-6 gap-y-2"
        >
          <h3 class="text-base font-semibold">
            <button
              type="button"
              data-plegar-grupo
              class="hover:bg-accent focus-visible:ring-ring/50 -mx-1 flex items-center gap-2 rounded-md px-1 py-0.5 text-left outline-none focus-visible:ring-[3px]"
              :aria-expanded="!grupoPlegado(grupo)"
              @click="alternarGrupo(grupo)"
            >
              <ChevronRight v-if="grupoPlegado(grupo)" aria-hidden="true" class="size-4 shrink-0" />
              <ChevronDown v-else aria-hidden="true" class="size-4 shrink-0" />
              <span class="min-w-0 [overflow-wrap:anywhere]">{{ grupo.nombre }}</span>
              <span aria-hidden="true" class="text-muted-foreground font-normal">{{
                tareasDe(grupo).length
              }}</span>
              <span class="sr-only">{{ ` (${textoTareas(tareasDe(grupo).length)})` }}</span>
            </button>
          </h3>
          <BarraEstados
            v-if="grupo.estados.length > 0 && !grupoPlegado(grupo)"
            class="w-full sm:w-64"
            :estados="estadosBarra(grupo)"
            :titulo="grupo.nombre"
          />
        </div>

        <template v-if="!grupoPlegado(grupo)">
          <p v-if="grupo.estados.length === 0" class="text-muted-foreground text-sm">
            Este grupo no tiene estados. Añádelos en
            <RouterLink
              to="/ajustes/grupos-estados"
              class="text-primary underline underline-offset-4"
              >Ajustes</RouterLink
            >.
          </p>
          <template v-else>
            <p v-if="tareasDe(grupo).length === 0" class="text-muted-foreground text-sm">
              No hay tareas en este grupo.
            </p>

            <!-- Las columnas desplazan en horizontal dentro de su contenedor, sin
             desbordar la página en pantallas estrechas. `relative` hace que los
             textos sr-only (posición absoluta) de las columnas se recorten aquí:
             sin él se posicionaban respecto a un antecesor fuera del scroll y
             ensanchaban la página. Los carriles se reparten el ancho por igual
             (flex-1 basis-0) con un mínimo de 12rem, así que en una pantalla de
             escritorio caben todos sin desplazar; solo en pantallas estrechas
             desplazan en horizontal. Cada carril es un contenedor (`@container`):
             con «2 tarjetas por fila» pone 2 solo si mide al menos 26rem y, si
             no, 1. -->
            <div
              data-columnas-tablero
              class="relative flex max-w-full items-start gap-3 overflow-x-auto pb-2"
            >
              <section
                v-for="estado in grupo.estados"
                :key="estado.id"
                :aria-label="`Estado ${estado.nombre}`"
                :data-destino="idColumnaDestino === estado.id ? 'true' : undefined"
                :class="[
                  'bg-muted @container relative flex min-w-48 flex-1 basis-0 flex-col rounded-lg border',
                  idColumnaDestino === estado.id && 'ring-primary ring-2',
                ]"
                @dragover="alArrastrarSobre($event, estado)"
                @dragleave="alSalirDeColumna($event, estado)"
                @drop="alSoltar($event, estado)"
              >
                <h3
                  :class="[
                    'flex items-center gap-2 rounded-t-lg px-3 py-2 text-sm font-semibold',
                    colorDe(estado).cabecera,
                  ]"
                >
                  <span class="min-w-0 [overflow-wrap:anywhere]">{{ estado.nombre }}</span>
                  <span data-contador aria-hidden="true" class="font-normal">{{
                    tareasEn(estado).length
                  }}</span>
                  <span class="sr-only">{{ ` (${textoTareas(tareasEn(estado).length)})` }}</span>
                  <button
                    v-if="agrupar && bloquesDe(estado).length > 0"
                    type="button"
                    data-plegar-carril
                    class="focus-visible:ring-ring/50 -my-1 ml-auto shrink-0 rounded-sm p-1 outline-none hover:bg-black/10 focus-visible:ring-[3px] dark:hover:bg-white/10 [&_svg]:size-4"
                    :aria-label="etiquetaCarril(estado)"
                    :title="etiquetaCarril(estado)"
                    @click="alternarCarril(estado)"
                  >
                    <ChevronsUpDown v-if="carrilContraido(estado)" aria-hidden="true" />
                    <ChevronsDownUp v-else aria-hidden="true" />
                  </button>
                </h3>

                <div class="flex flex-col gap-2 p-2">
                  <!-- Sin agrupar hay un único bloque, sin cabecera. -->
                  <template v-for="(bloque, indice) in bloquesDe(estado)" :key="bloque.clave">
                    <!-- Una línea separa cada grupo de subestado del anterior. -->
                    <hr
                      v-if="agrupar && indice > 0"
                      data-separador-subestado
                      aria-hidden="true"
                      :class="['my-1 border-t-2', colorDe(estado).separador]"
                    />
                    <h4
                      v-if="agrupar"
                      :data-bloque-subestado="bloque.clave"
                      :data-destino-subestado="
                        esBloqueDestino(estado, bloque) ? nombreBloque(bloque) : undefined
                      "
                      :class="[
                        'rounded-md text-sm',
                        esBloqueDestino(estado, bloque) && 'bg-background/80 ring-ring ring-2',
                      ]"
                    >
                      <button
                        type="button"
                        data-cabecera-grupo
                        class="hover:bg-background/60 focus-visible:ring-ring/50 flex w-full items-center gap-2 rounded-md px-1 py-1 text-left outline-none focus-visible:ring-[3px]"
                        :aria-expanded="!estaPlegado(estado, bloque)"
                        :aria-controls="
                          estaPlegado(estado, bloque) ? undefined : idBloque(estado, indice)
                        "
                        @click="alternarBloque(estado, bloque)"
                      >
                        <ChevronRight
                          v-if="estaPlegado(estado, bloque)"
                          aria-hidden="true"
                          class="size-4 shrink-0"
                        />
                        <ChevronDown v-else aria-hidden="true" class="size-4 shrink-0" />
                        <span
                          v-if="bloque.subestado"
                          data-pildora-grupo
                          :class="`${CLASE_PILDORA} ${colorEtiqueta(bloque.subestado)} min-w-0 [overflow-wrap:anywhere]`"
                          >{{ bloque.subestado }}</span
                        >
                        <span v-else data-pildora-grupo class="min-w-0 font-medium"
                          >Sin subestado</span
                        >
                        <span aria-hidden="true" class="text-muted-foreground">{{
                          bloque.tareas.length
                        }}</span>
                        <span class="sr-only">{{ ` (${textoTareas(bloque.tareas.length)})` }}</span>
                      </button>
                    </h4>
                    <ul
                      v-if="!estaPlegado(estado, bloque)"
                      :id="agrupar ? idBloque(estado, indice) : undefined"
                      :aria-label="etiquetaLista(estado, bloque)"
                      :data-bloque-subestado="agrupar ? bloque.clave : undefined"
                      :data-destino-subestado="
                        esBloqueDestino(estado, bloque) ? nombreBloque(bloque) : undefined
                      "
                      :class="[
                        'grid gap-2 rounded-md',
                        tarjetasPorFila === 2 ? 'grid-cols-1 @[26rem]:grid-cols-2' : 'grid-cols-1',
                        esBloqueDestino(estado, bloque) && 'ring-ring ring-2 ring-offset-2',
                      ]"
                    >
                      <!-- Una línea encima o debajo marca dónde quedará la tarjeta. -->
                      <li
                        v-for="tarea in bloque.tareas"
                        :key="tarea.id"
                        :data-insertar="ladoInsercion(tarea)"
                        :class="[
                          'relative flex flex-col',
                          ladoInsercion(tarea) === 'antes' &&
                            'before:bg-primary before:absolute before:inset-x-0 before:-top-[5px] before:h-0.5 before:rounded-full',
                          ladoInsercion(tarea) === 'despues' &&
                            'after:bg-primary after:absolute after:inset-x-0 after:-bottom-[5px] after:h-0.5 after:rounded-full',
                        ]"
                        @dragover="alArrastrarSobreTarjeta($event, tarea)"
                      >
                        <div
                          data-tarjeta
                          draggable="true"
                          :data-resaltada="tareaResaltada(tarea) ? '' : undefined"
                          :data-en-foco="tiendaFoco.esTareaEnFoco(tarea.id) ? 'true' : undefined"
                          :class="[
                            'text-card-foreground group/tarjeta relative flex flex-col gap-2 rounded-lg border p-3 shadow-xs',
                            clasesTarjeta(tarea),
                            idArrastrada === tarea.id && 'opacity-50',
                          ]"
                          @dragstart="alEmpezarArrastre($event, tarea)"
                          @dragend="terminarArrastre"
                        >
                          <div class="flex items-start justify-between gap-2">
                            <button
                              type="button"
                              data-nombre-tarjeta
                              class="focus-visible:ring-ring/50 line-clamp-2 rounded-sm text-left text-sm font-medium outline-none [overflow-wrap:anywhere] hover:underline focus-visible:ring-[3px]"
                              :class="tarea.completada ? 'line-through' : ''"
                              @click="emit('verDetalle', tarea.id)"
                            >
                              {{ tarea.nombre
                              }}<span v-if="tareaResaltada(tarea)" class="sr-only">{{
                                ' (Asignada a la persona filtrada)'
                              }}</span>
                            </button>
                            <InsigniaFoco
                              v-if="tiendaFoco.esTareaEnFoco(tarea.id)"
                              class="mt-0.5"
                            />
                            <InsigniaHibernada v-if="estaHibernada(tarea)" class="mt-0.5" />
                            <AvisoVencimiento
                              class="mt-0.5"
                              :vencimiento="tarea.fecha_vencimiento"
                              :completada="tarea.completada"
                              :congelada-en="instanteCongelado(tarea)"
                            />
                          </div>

                          <div
                            v-if="tarea.asignados.length > 0 || tarea.fecha_vencimiento"
                            class="text-muted-foreground flex flex-wrap items-center gap-x-3 gap-y-1 text-xs"
                          >
                            <ul
                              v-if="tarea.asignados.length > 0"
                              aria-label="Asignados"
                              class="flex -space-x-0.5 [&_[data-testid=avatar-persona]]:ring-card"
                            >
                              <li v-for="persona in tarea.asignados" :key="persona" class="flex">
                                <NombreRelacionado
                                  tipo="persona"
                                  :nombre="persona"
                                  class="rounded-full"
                                >
                                  <AvatarPersona :nombre="persona" />
                                </NombreRelacionado>
                              </li>
                            </ul>
                            <span
                              v-if="tarea.fecha_vencimiento"
                              class="flex flex-wrap items-center gap-x-2"
                            >
                              <span class="sr-only">{{ 'Vencimiento: ' }}</span>
                              <VencimientoCorto
                                :vencimiento="tarea.fecha_vencimiento"
                                :completada="tarea.completada"
                                :congelada-en="instanteCongelado(tarea)"
                                class="text-foreground"
                              />
                              <!-- Completada, la cuenta atrás ya no importa: basta la fecha. -->
                              <ContadorVencimiento
                                v-if="!tarea.completada"
                                :vencimiento="tarea.fecha_vencimiento"
                                :congelada-en="instanteCongelado(tarea)"
                                :hibernada="estaHibernada(tarea)"
                              />
                            </span>
                          </div>

                          <p v-if="tarea.subestado" class="flex">
                            <span class="sr-only">{{ 'Subestado: ' }}</span>
                            <NombreRelacionado
                              tipo="subestado"
                              :nombre="tarea.subestado"
                              class="rounded-full"
                              ><span
                                data-testid="subestado-tablero"
                                :class="`${CLASE_PILDORA} ${colorEtiqueta(tarea.subestado)} gap-1 ring-1 ring-current/30 ring-inset [overflow-wrap:anywhere]`"
                                ><CircleDot class="size-3 shrink-0" aria-hidden="true" />{{
                                  tarea.subestado
                                }}</span
                              ></NombreRelacionado
                            >
                          </p>

                          <ul
                            v-if="tarea.etiquetas.length > 0"
                            aria-label="Etiquetas"
                            class="flex flex-wrap gap-1"
                          >
                            <li
                              v-for="etiqueta in tarea.etiquetas"
                              :key="etiqueta"
                              :class="`${CLASE_PILDORA} ${colorEtiqueta(etiqueta)} [overflow-wrap:anywhere]`"
                            >
                              <NombreRelacionado tipo="etiqueta" :nombre="etiqueta" />
                            </li>
                          </ul>

                          <div class="-mx-1 -mb-1 flex flex-wrap items-center gap-1">
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              class="text-muted-foreground gap-1 px-2"
                              :aria-label="`${tarea.subtareas.length} subtareas de ${tarea.nombre}`"
                              :title="`${tarea.subtareas.length} subtareas de ${tarea.nombre}`"
                              :aria-expanded="idsDesplegadas.has(tarea.id)"
                              :aria-controls="
                                idsDesplegadas.has(tarea.id) ? idPanelSubtareas(tarea) : undefined
                              "
                              @click="alternarSubtareas(tarea)"
                            >
                              {{ tarea.subtareas.length }}
                              <ListTree aria-hidden="true" />
                            </Button>
                            <span data-acciones-discretas :class="clasesAccionesDiscretas(tarea)">
                              <Button
                                type="button"
                                variant="ghost"
                                size="icon"
                                class="text-muted-foreground size-8"
                                :aria-label="`Comentarios de ${tarea.nombre}`"
                                :title="`Comentarios de ${tarea.nombre}`"
                                @click="emit('verDetalle', tarea.id)"
                              >
                                <MessageSquare aria-hidden="true" />
                              </Button>
                              <BotonFoco :tarea-id="tarea.id" :nombre="tarea.nombre" compacto />
                              <BotonSiguientes
                                :tarea-id="tarea.id"
                                :nombre="tarea.nombre"
                                :completada="tarea.completada"
                                compacto
                              />
                              <BotonHibernar :tarea="tarea" compacto />
                            </span>
                            <Button
                              v-if="tarea.vinculadas.length > 0"
                              type="button"
                              variant="ghost"
                              size="sm"
                              data-boton-relacionadas
                              class="text-muted-foreground gap-1 px-2"
                              :aria-label="`${tarea.vinculadas.length} tareas relacionadas de ${tarea.nombre}`"
                              :title="`${tarea.vinculadas.length} tareas relacionadas de ${tarea.nombre}`"
                              :aria-expanded="idsRelacionadasDesplegadas.has(tarea.id)"
                              :aria-controls="
                                idsRelacionadasDesplegadas.has(tarea.id)
                                  ? idPanelRelacionadas(tarea)
                                  : undefined
                              "
                              @click="alternarRelacionadas(tarea)"
                            >
                              {{ tarea.vinculadas.length }}
                              <Link2 aria-hidden="true" />
                            </Button>

                            <Popover
                              :open="idMenuAbierto === tarea.id"
                              @update:open="(abierto: boolean) => alCambiarMenu(tarea, abierto)"
                            >
                              <PopoverTrigger as-child>
                                <Button
                                  :id="idBotonMover(tarea)"
                                  type="button"
                                  variant="ghost"
                                  size="sm"
                                  class="text-muted-foreground ml-auto px-2"
                                  :aria-label="`Mover a… (${tarea.nombre})`"
                                >
                                  <MoveRight aria-hidden="true" />
                                  Mover a…
                                </Button>
                              </PopoverTrigger>
                              <PopoverContent
                                align="end"
                                class="w-56 p-2"
                                data-menu-mover
                                @close-auto-focus="alDevolverFocoMenu"
                              >
                                <p
                                  :id="`menu-mover-${tarea.id}`"
                                  class="px-2 py-1 text-sm font-medium"
                                >
                                  Mover a
                                </p>
                                <ul
                                  v-if="otrosEstados(tarea).length > 0"
                                  :aria-labelledby="`menu-mover-${tarea.id}`"
                                  class="flex flex-col"
                                >
                                  <li v-for="destino in otrosEstados(tarea)" :key="destino.id">
                                    <Button
                                      type="button"
                                      variant="ghost"
                                      size="sm"
                                      class="w-full justify-start"
                                      @click="mover(tarea, destino)"
                                      >{{ destino.nombre }}</Button
                                    >
                                  </li>
                                </ul>
                                <p v-else class="text-muted-foreground px-2 py-1 text-sm">
                                  No hay otros estados en el grupo.
                                </p>
                                <template
                                  v-if="
                                    modoOrden === 'manual' &&
                                    (posicionEnBloque(tarea) > 0 || puedeBajar(tarea))
                                  "
                                >
                                  <p
                                    :id="`menu-orden-${tarea.id}`"
                                    class="mt-1 border-t px-2 pt-2 pb-1 text-sm font-medium"
                                  >
                                    Orden en la columna
                                  </p>
                                  <ul
                                    :aria-labelledby="`menu-orden-${tarea.id}`"
                                    class="flex flex-col"
                                  >
                                    <li v-if="posicionEnBloque(tarea) > 0">
                                      <Button
                                        type="button"
                                        variant="ghost"
                                        size="sm"
                                        class="w-full justify-start"
                                        :aria-label="`Subir ${tarea.nombre} una posición`"
                                        @click="desplazar(tarea, -1)"
                                      >
                                        <ArrowUp aria-hidden="true" />
                                        Subir
                                      </Button>
                                    </li>
                                    <li v-if="puedeBajar(tarea)">
                                      <Button
                                        type="button"
                                        variant="ghost"
                                        size="sm"
                                        class="w-full justify-start"
                                        :aria-label="`Bajar ${tarea.nombre} una posición`"
                                        @click="desplazar(tarea, 1)"
                                      >
                                        <ArrowDown aria-hidden="true" />
                                        Bajar
                                      </Button>
                                    </li>
                                  </ul>
                                </template>
                              </PopoverContent>
                            </Popover>
                          </div>
                        </div>

                        <!-- Subtareas: tarjetas sangradas bajo la tarea, unidas por
                       una línea que baja desde la tarjeta. -->
                        <div
                          v-if="idsDesplegadas.has(tarea.id)"
                          :id="idPanelSubtareas(tarea)"
                          class="border-border ml-4 flex flex-col gap-1.5 border-l-2 pt-1.5 pl-3"
                        >
                          <ul
                            v-if="tarea.subtareas.length > 0"
                            :aria-label="`Subtareas de ${tarea.nombre}`"
                            class="flex flex-col gap-1.5"
                          >
                            <li
                              v-for="subtarea in tarea.subtareas"
                              :key="subtarea.id"
                              class="before:border-border relative before:absolute before:top-1/2 before:-left-3 before:w-3 before:border-t-2"
                            >
                              <div
                                data-subtarea
                                :data-resaltada="subtareaResaltada(subtarea) ? '' : undefined"
                                :data-coincide-busqueda="
                                  subtareaCoincide(subtarea) ? '' : undefined
                                "
                                :data-en-foco="
                                  tiendaFoco.esSubtareaEnFoco(subtarea.id) ? 'true' : undefined
                                "
                                :class="[
                                  'text-card-foreground flex flex-wrap items-center gap-2 rounded-md border px-2.5 py-1.5 shadow-xs',
                                  clasesSubtarea(subtarea),
                                ]"
                              >
                                <button
                                  type="button"
                                  data-nombre-subtarea
                                  class="focus-visible:ring-ring/50 min-w-0 flex-1 basis-32 rounded-sm text-left text-sm outline-none [overflow-wrap:anywhere] hover:underline focus-visible:ring-[3px]"
                                  :class="
                                    subtarea.resuelta ? 'text-muted-foreground line-through' : ''
                                  "
                                  @click="emit('verDetalle', tarea.id)"
                                >
                                  {{ subtarea.nombre
                                  }}<span v-if="subtarea.resuelta" class="sr-only">{{
                                    ' (resuelta)'
                                  }}</span
                                  ><span v-if="subtareaResaltada(subtarea)" class="sr-only">{{
                                    ' (Asignada a la persona filtrada)'
                                  }}</span
                                  ><span v-if="subtareaCoincide(subtarea)" class="sr-only">{{
                                    ' (Coincide con la búsqueda)'
                                  }}</span>
                                </button>
                                <!-- Como en la tarjeta de la tarea: fecha corta y cuenta
                                 atrás; resuelta (o la tarea completada), basta la fecha.
                                 Si no cabe junto al nombre (que pide 8rem), la fecha y los
                                 iconos bajan a la línea siguiente. -->
                                <span
                                  v-if="subtarea.fecha_vencimiento"
                                  data-vencimiento-subtarea
                                  class="text-muted-foreground flex shrink-0 flex-wrap items-center gap-x-2 text-xs"
                                >
                                  <span class="sr-only">{{ 'Vencimiento: ' }}</span>
                                  <VencimientoCorto
                                    :vencimiento="subtarea.fecha_vencimiento"
                                    :completada="tarea.completada || subtarea.resuelta"
                                    :congelada-en="instanteCongelado(tarea)"
                                    class="text-foreground"
                                  />
                                  <ContadorVencimiento
                                    v-if="!tarea.completada && !subtarea.resuelta"
                                    :vencimiento="subtarea.fecha_vencimiento"
                                    :congelada-en="instanteCongelado(tarea)"
                                    :hibernada="estaHibernada(tarea)"
                                  />
                                </span>
                                <NombreRelacionado
                                  v-if="subtarea.asignado"
                                  tipo="persona"
                                  :nombre="subtarea.asignado"
                                  class="rounded-full"
                                >
                                  <AvatarPersona :nombre="subtarea.asignado" />
                                </NombreRelacionado>
                                <InsigniaFoco v-if="tiendaFoco.esSubtareaEnFoco(subtarea.id)" />
                                <BotonSiguientes
                                  :tarea-id="tarea.id"
                                  :subtarea-id="subtarea.id"
                                  :nombre="subtarea.nombre"
                                  :completada="tarea.completada || subtarea.resuelta"
                                  compacto
                                  class="-my-1"
                                />
                                <BotonFoco
                                  :tarea-id="tarea.id"
                                  :subtarea-id="subtarea.id"
                                  :nombre="subtarea.nombre"
                                  compacto
                                  class="-my-1 -mr-1.5"
                                />
                              </div>
                            </li>
                          </ul>

                          <form
                            v-if="idAltaAbierta === tarea.id"
                            class="flex flex-col gap-1.5"
                            novalidate
                            @submit.prevent="guardarSubtarea(tarea)"
                          >
                            <Label :for="idCampoSubtarea(tarea)" class="sr-only"
                              >Nombre de la subtarea</Label
                            >
                            <Input
                              :id="idCampoSubtarea(tarea)"
                              v-model="nombreNueva"
                              name="nombre-subtarea"
                              placeholder="Nombre de la subtarea"
                              autocomplete="off"
                              :maxlength="MAX_NOMBRE_SUBTAREA"
                              :aria-invalid="errorNueva ? 'true' : undefined"
                              :aria-describedby="
                                errorNueva ? `${idCampoSubtarea(tarea)}-error` : undefined
                              "
                              class="bg-card h-8"
                              @keydown.esc.prevent.stop="cancelarAltaSubtarea(tarea)"
                            />
                            <Label :for="`${idCampoSubtarea(tarea)}-vencimiento`" class="text-xs"
                              >Fecha de vencimiento de la subtarea</Label
                            >
                            <SelectorFechaHora
                              :id="`${idCampoSubtarea(tarea)}-vencimiento`"
                              v-model="vencimientoNueva"
                              etiqueta="Fecha de vencimiento de la subtarea"
                              anulable
                              :aria-invalid="
                                errorNueva === ERROR_FECHA_VENCIMIENTO ? 'true' : undefined
                              "
                            />
                            <p
                              v-if="errorNueva"
                              :id="`${idCampoSubtarea(tarea)}-error`"
                              role="alert"
                              class="text-destructive text-xs"
                            >
                              {{ errorNueva }}
                            </p>
                            <div class="flex gap-1">
                              <Button
                                type="submit"
                                size="sm"
                                :disabled="guardandoNueva"
                                aria-label="Guardar subtarea"
                                >Guardar</Button
                              >
                              <Button
                                type="button"
                                variant="ghost"
                                size="sm"
                                aria-label="Cancelar subtarea"
                                @click="cancelarAltaSubtarea(tarea)"
                                >Cancelar</Button
                              >
                            </div>
                          </form>
                          <Button
                            v-else
                            :id="idBotonAgregar(tarea)"
                            type="button"
                            variant="ghost"
                            size="sm"
                            class="text-muted-foreground justify-start px-2"
                            :aria-label="`Agregar subtarea a ${tarea.nombre}`"
                            @click="abrirAltaSubtarea(tarea)"
                          >
                            <Plus aria-hidden="true" />
                            Agregar subtarea
                          </Button>
                        </div>

                        <!-- Tareas relacionadas: el mismo árbol que las subtareas. -->
                        <div
                          v-if="idsRelacionadasDesplegadas.has(tarea.id)"
                          :id="idPanelRelacionadas(tarea)"
                          class="border-border ml-4 flex flex-col gap-1.5 border-l-2 pt-1.5 pl-3"
                        >
                          <ul
                            :aria-label="`Tareas relacionadas de ${tarea.nombre}`"
                            class="flex flex-col gap-1.5"
                          >
                            <li
                              v-for="relacionada in relacionadasDe(tarea)"
                              :key="relacionada.id"
                              class="before:border-border relative before:absolute before:top-1/2 before:-left-3 before:w-3 before:border-t-2"
                            >
                              <div
                                data-relacionada
                                :data-en-foco="
                                  tiendaFoco.esTareaEnFoco(relacionada.id) ? 'true' : undefined
                                "
                                :class="[
                                  'text-card-foreground flex items-center gap-2 rounded-md border px-2.5 py-1.5 shadow-xs',
                                  tiendaFoco.esTareaEnFoco(relacionada.id)
                                    ? CLASES_FOCO
                                    : relacionada.completada
                                      ? 'bg-muted/50'
                                      : 'bg-card',
                                ]"
                              >
                                <Link2
                                  class="text-muted-foreground size-3.5 shrink-0"
                                  aria-hidden="true"
                                />
                                <button
                                  type="button"
                                  data-nombre-relacionada
                                  class="focus-visible:ring-ring/50 min-w-0 flex-1 rounded-sm text-left text-sm outline-none [overflow-wrap:anywhere] hover:underline focus-visible:ring-[3px]"
                                  :class="
                                    relacionada.completada
                                      ? 'text-muted-foreground line-through'
                                      : ''
                                  "
                                  @click="emit('verDetalle', relacionada.id)"
                                >
                                  {{ relacionada.nombre
                                  }}<span v-if="relacionada.completada" class="sr-only">{{
                                    ' (completada)'
                                  }}</span>
                                </button>
                                <InsigniaFoco v-if="tiendaFoco.esTareaEnFoco(relacionada.id)" />
                                <InsigniaHibernada v-if="estaHibernada(relacionada)" />
                              </div>
                            </li>
                          </ul>
                        </div>
                      </li>
                    </ul>
                  </template>

                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    class="justify-start"
                    :aria-label="`Añadir tarea en ${estado.nombre}`"
                    @click="emit('anadirTarea', grupo.id, estado.id)"
                  >
                    <Plus aria-hidden="true" />
                    Añadir tarea
                  </Button>
                </div>
              </section>
            </div>
          </template>
        </template>
      </component>
    </template>

    <p class="sr-only" aria-live="polite" data-anuncio-tablero>{{ anuncio }}</p>
  </div>
</template>
