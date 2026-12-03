import { CLASE_PILDORA, PILDORA_PRIORIDAD } from '@/lib/coloresTarea'

// Clases compartidas por las pantallas de personas y CPOs, con los mismos
// patrones visuales que «Mi trabajo» (VistaTareas, DetalleTarea, FormularioTarea):
// superficies de tarjeta, tablas con cabecera gris y filas en cebra, píldoras y
// listas desplegables. Son cadenas porque los componentes de tabla declaran
// `class` como `string`.

/** Superficie de tarjeta que destaca sobre el lienzo (la tabla y la barra de tareas). */
export const CLASE_SUPERFICIE = 'bg-card text-card-foreground rounded-xl border shadow-xs'

/** Tarjeta con relleno, como las del detalle de una tarea. */
export const CLASE_TARJETA = `${CLASE_SUPERFICIE} p-4`

/** Título de una tarjeta, como «Descripción» o «Fechas» en el detalle de una tarea. */
export const CLASE_TITULO_TARJETA =
  'text-muted-foreground mb-3 text-xs font-semibold tracking-wide uppercase'

/** Título de una sección de la página, como «Subtareas» en el detalle de una tarea. */
export const CLASE_TITULO_SECCION = 'text-base font-semibold'

/** Texto de «no hay nada», como «Todavía no hay tareas.». */
export const CLASE_VACIO = 'text-muted-foreground text-sm'

/** Lista desplegable nativa con el aspecto de `Input`, como «Estado del grupo». */
export const CLASE_SELECT =
  'border-input dark:bg-input/30 bg-background focus-visible:border-ring focus-visible:ring-ring/50 h-9 w-full min-w-0 rounded-md border px-3 py-1 text-base shadow-xs outline-none focus-visible:ring-[3px] md:text-sm'

// --- Tablas ----------------------------------------------------------------------
// Cebra y resaltado opacos (mezclados con el fondo de la tarjeta), como en la
// tabla de tareas: la primera columna, fija al desplazar en horizontal, hereda
// el fondo de la fila y tapa lo que pasa por debajo.

/** Fila de la cabecera: fondo gris sin resaltado al pasar el ratón. */
export const CLASE_FILA_CABECERA = 'bg-muted hover:bg-muted'

const FONDO_FILA = 'bg-card'
const FONDO_FILA_ALTERNA = 'bg-[color-mix(in_oklab,var(--muted)_40%,var(--card))]'
const RESALTADO_FILA = 'hover:bg-[color-mix(in_oklab,var(--muted)_75%,var(--card))]'

/** Fondo de una fila de datos según su posición (cebra). */
export function claseFila(indice: number): string {
  return `${RESALTADO_FILA} ${indice % 2 === 1 ? FONDO_FILA_ALTERNA : FONDO_FILA}`
}

/** Primera columna fija al desplazar la tabla en horizontal, con una línea a su derecha. */
export const CLASE_COLUMNA_FIJA = 'sticky left-0 z-10 shadow-[inset_-1px_0_0_var(--border)]'

/** Pie de la tabla (los totales). */
export const CLASE_FILA_TOTAL = 'bg-muted hover:bg-muted border-t font-semibold'

/** Celda numérica: alineada a la derecha y con cifras de ancho fijo. */
export const CLASE_NUMERO = 'text-right tabular-nums'

/** Celda numérica en rojo si el valor es negativo (CPO excedida, saldo, pendiente). */
export function claseNumero(negativo: boolean, base = ''): string {
  return `${CLASE_NUMERO} ${base} ${negativo ? 'text-destructive font-medium' : ''}`.trim()
}

// --- Píldoras ----------------------------------------------------------------------

/** «Excedida»: la píldora roja de la prioridad más alta. */
export const CLASE_PILDORA_EXCEDIDA = `${CLASE_PILDORA} ${PILDORA_PRIORIDAD[1]}`

/** «Pdte CPO»: la píldora naranja de la prioridad 2, un aviso sin llegar a error. */
export const CLASE_PILDORA_PENDIENTE = `${CLASE_PILDORA} ${PILDORA_PRIORIDAD[2]} whitespace-nowrap`
