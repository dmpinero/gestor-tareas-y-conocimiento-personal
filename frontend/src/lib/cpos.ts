import type { ConsumoCpo, ConsumoPersona, CpoDetalle, CpoResumen, Persona } from '@/api/tipos'

// Reglas y formatos de las personas, las CPOs y sus consumos. Las reglas son
// las mismas que aplica la API; validarlas aquí evita la ida y vuelta y deja el
// mensaje junto al campo.

export const MAX_NOMBRE_PERSONA = 100
export const MAX_CODIGO_CPO = 50
export const MAX_HORAS_CPO = 99999.99
export const MAX_HORAS_CONSUMO = 9999.99
export const MAX_TARIFA = 9999.99
export const MAX_FACTURADO = 99999999.99
export const MAX_DESCRIPCION_CPO = 500
export const MAX_OBSERVACIONES_CPO = 2000

export const ERROR_NOMBRE_PERSONA_OBLIGATORIO = 'El nombre es obligatorio.'
export const ERROR_NOMBRE_PERSONA_LARGO = `El nombre no puede superar los ${MAX_NOMBRE_PERSONA} caracteres.`
export const ERROR_CODIGO_CPO_OBLIGATORIO = 'El código es obligatorio.'
export const ERROR_CODIGO_CPO_LARGO = `El código no puede superar los ${MAX_CODIGO_CPO} caracteres.`
export const ERROR_HORAS = 'Las horas deben ser un número mayor que 0, con 2 decimales como mucho.'
export const ERROR_PERSONAS_CPO = 'Elige al menos una persona.'
export const ERROR_TARIFA = 'La tarifa debe ser un número mayor que 0, con 2 decimales como mucho.'
export const ERROR_FACTURADO =
  'El facturado debe ser un número mayor o igual que 0, con 2 decimales como mucho.'
export const ERROR_DESCRIPCION_LARGA = `La descripción no puede superar los ${MAX_DESCRIPCION_CPO} caracteres.`
export const ERROR_OBSERVACIONES_LARGAS = `Las observaciones no pueden superar los ${MAX_OBSERVACIONES_CPO} caracteres.`

const MESES = [
  'Enero',
  'Febrero',
  'Marzo',
  'Abril',
  'Mayo',
  'Junio',
  'Julio',
  'Agosto',
  'Septiembre',
  'Octubre',
  'Noviembre',
  'Diciembre',
]

const FORMATO_HORAS = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 2 })
const FORMATO_EUROS = new Intl.NumberFormat('es-ES', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

/** Importe con 2 decimales, coma decimal y «€»: «1234,50 €». */
export function formatearEuros(importe: number): string {
  return `${FORMATO_EUROS.format(importe)} €`
}

/** Redondeo a 2 decimales sin restos de coma flotante. */
function redondear(valor: number): number {
  return Math.round((valor + Number.EPSILON) * 100) / 100
}

/** Horas con 2 decimales como mucho y coma decimal: «12,5». */
export function formatearHoras(horas: number): string {
  return FORMATO_HORAS.format(horas)
}

/** «2026-11» → «Noviembre de 2026». */
export function formatearMes(mes: string): string {
  const partes = /^(\d{4})-(\d{2})$/.exec(mes)
  const nombre = partes ? MESES[Number(partes[2]) - 1] : undefined
  return partes && nombre ? `${nombre} de ${partes[1]}` : mes
}

/** Horas válidas (> 0, ≤ `maximo`, 2 decimales como mucho; admite coma
 * decimal) o el mensaje de error. */
export function validarHoras(
  valor: string | number | null | undefined,
  maximo: number,
): { horas: number } | { error: string } {
  const horas = leerDecimal(valor)
  if (horas === null || horas <= 0) return { error: ERROR_HORAS }
  if (horas > maximo) return { error: `Las horas no pueden superar ${formatearHoras(maximo)}.` }
  return { horas }
}

/** Número ≥ 0 con 2 decimales como mucho (admite coma decimal), o null. */
function leerDecimal(valor: string | number | null | undefined): number | null {
  const texto = String(valor ?? '')
    .trim()
    .replace(',', '.')
  return /^\d+(\.\d{1,2})?$/.test(texto) ? Number(texto) : null
}

function textoOpcional(valor: string | null | undefined): string | null {
  const recortado = (valor ?? '').trim()
  return recortado ? recortado : null
}

/** Nombre recortado y válido, o el mensaje de error. */
export function validarNombrePersona(nombre: string): { nombre: string } | { error: string } {
  const recortado = nombre.trim()
  if (!recortado) return { error: ERROR_NOMBRE_PERSONA_OBLIGATORIO }
  if (recortado.length > MAX_NOMBRE_PERSONA) return { error: ERROR_NOMBRE_PERSONA_LARGO }
  return { nombre: recortado }
}

export interface FormularioCpo {
  codigo: string
  horas: string | number | null
  personas: number[]
  descripcion?: string | null
  /** Vacía = sin tarifa. */
  tarifa?: string | number | null
  /** Vacío = 0. */
  facturado?: string | number | null
  observaciones?: string | null
}

export interface ErroresCpo {
  codigo?: string
  horas?: string
  personas?: string
  descripcion?: string
  tarifa?: string
  facturado?: string
  observaciones?: string
}

/** Cuerpo completo de la CPO para la API (el PUT es reemplazo completo). */
export interface DatosFormularioCpo {
  codigo: string
  horas: number
  personas: number[]
  descripcion: string | null
  tarifa: number | null
  facturado: number
  observaciones: string | null
}

/** Datos de la CPO listos para la API, o el error de cada campo que no vale. */
export function validarCpo(
  formulario: FormularioCpo,
): { datos: DatosFormularioCpo } | { errores: ErroresCpo } {
  const errores: ErroresCpo = {}
  const codigo = formulario.codigo.trim()
  if (!codigo) errores.codigo = ERROR_CODIGO_CPO_OBLIGATORIO
  else if (codigo.length > MAX_CODIGO_CPO) errores.codigo = ERROR_CODIGO_CPO_LARGO
  const horas = validarHoras(formulario.horas, MAX_HORAS_CPO)
  if ('error' in horas) errores.horas = horas.error
  const personas = [...new Set(formulario.personas)]
  if (personas.length === 0) errores.personas = ERROR_PERSONAS_CPO

  const descripcion = textoOpcional(formulario.descripcion)
  if (descripcion && descripcion.length > MAX_DESCRIPCION_CPO) {
    errores.descripcion = ERROR_DESCRIPCION_LARGA
  }

  let tarifa: number | null = null
  if (String(formulario.tarifa ?? '').trim() !== '') {
    tarifa = leerDecimal(formulario.tarifa)
    if (tarifa === null || tarifa <= 0) errores.tarifa = ERROR_TARIFA
    else if (tarifa > MAX_TARIFA) {
      errores.tarifa = `La tarifa no puede superar ${formatearHoras(MAX_TARIFA)}.`
    }
  }

  let facturado: number | null = 0
  if (String(formulario.facturado ?? '').trim() !== '') {
    facturado = leerDecimal(formulario.facturado)
    if (facturado === null) errores.facturado = ERROR_FACTURADO
    else if (facturado > MAX_FACTURADO) {
      errores.facturado = `El facturado no puede superar ${formatearHoras(MAX_FACTURADO)}.`
    }
  }

  const observaciones = textoOpcional(formulario.observaciones)
  if (observaciones && observaciones.length > MAX_OBSERVACIONES_CPO) {
    errores.observaciones = ERROR_OBSERVACIONES_LARGAS
  }

  if (Object.keys(errores).length > 0 || 'error' in horas || facturado === null) {
    return { errores }
  }
  return {
    datos: { codigo, horas: horas.horas, personas, descripcion, tarifa, facturado, observaciones },
  }
}

/** Sustituye (o añade) la CPO en la lista, sin sus consumos, ordenada por código
 * como la API. */
export function colocarCpo(lista: readonly CpoResumen[], cpo: CpoDetalle): CpoResumen[] {
  const { consumos, ...resumen } = cpo
  void consumos
  return [...lista.filter((c) => c.id !== cpo.id), resumen].sort((a, b) =>
    a.codigo.localeCompare(b.codigo, 'es', { sensitivity: 'base' }),
  )
}

/** Las opciones del selector de año, de más reciente a más antiguo: siempre el
 * año anterior, el actual y el siguiente (para cerrar el pasado y adelantar el
 * próximo aunque aún no tengan horas), más los años con datos (por sus meses
 * «YYYY-MM»). */
export function aniosDisponibles(meses: readonly string[], actual: number): number[] {
  const anios = new Set([
    actual - 1,
    actual,
    actual + 1,
    ...meses.map((mes) => Number(mes.slice(0, 4))),
  ])
  return [...anios].filter((anio) => Number.isInteger(anio)).sort((a, b) => b - a)
}

/** Los 12 meses del año como «YYYY-MM». */
export function mesesDelAnio(anio: number): string[] {
  return Array.from({ length: 12 }, (_, i) => `${anio}-${String(i + 1).padStart(2, '0')}`)
}

export interface FilaMatrizCpo {
  mes: string
  /** Consumo de cada persona (por id) en el mes, si lo hay. */
  celdas: Record<number, ConsumoCpo | undefined>
  total: number
  /** Total × tarifa; null sin tarifa. */
  euros: number | null
  /** En € con tarifa (importe − € de los meses anteriores, también de años
   * previos); en horas sin ella. */
  saldoInicio: number
  saldoFin: number
}

export interface MatrizCpo {
  personas: Persona[]
  enEuros: boolean
  filas: FilaMatrizCpo[]
  totales: { porPersona: Record<number, number>; total: number; euros: number | null }
}

/** Matriz «Intervenciones remotas» de una CPO en un año: los 12 meses en filas y
 * sus personas en columnas, con el total del mes, sus € y los saldos al inicio
 * y al final del mes. */
export function calcularMatrizCpo(cpo: CpoDetalle, anio: number): MatrizCpo {
  const tarifa = cpo.tarifa
  const enEuros = tarifa !== null
  const valorDe = (horas: number): number => (enEuros ? redondear(horas * tarifa) : horas)

  // Personas de la CPO y, por si acaso, las que tengan consumos sin estar ya.
  const personas = [...cpo.personas]
  for (const { persona } of cpo.consumos) {
    if (!personas.some((p) => p.id === persona.id)) personas.push(persona)
  }

  const horasPorMes = new Map<string, number>()
  for (const consumo of cpo.consumos) {
    horasPorMes.set(consumo.mes, redondear((horasPorMes.get(consumo.mes) ?? 0) + consumo.horas))
  }
  const meses = mesesDelAnio(anio)
  let saldo = enEuros ? (cpo.importe ?? redondear(cpo.horas * tarifa)) : cpo.horas
  for (const [mes, horas] of horasPorMes) {
    if (mes < meses[0]!) saldo = redondear(saldo - valorDe(horas))
  }

  const filas = meses.map((mes): FilaMatrizCpo => {
    const celdas: Record<number, ConsumoCpo | undefined> = {}
    for (const consumo of cpo.consumos) {
      if (consumo.mes === mes) celdas[consumo.persona.id] = consumo
    }
    const total = horasPorMes.get(mes) ?? 0
    const saldoInicio = saldo
    saldo = redondear(saldo - valorDe(total))
    return {
      mes,
      celdas,
      total,
      euros: enEuros ? valorDe(total) : null,
      saldoInicio,
      saldoFin: saldo,
    }
  })

  const porPersona: Record<number, number> = {}
  for (const persona of personas) {
    porPersona[persona.id] = sumarHoras(
      filas.flatMap((fila) => (fila.celdas[persona.id] ? [fila.celdas[persona.id]!] : [])),
    )
  }
  return {
    personas,
    enEuros,
    filas,
    totales: {
      porPersona,
      total: sumarHoras(filas.map((fila) => ({ horas: fila.total }))),
      euros: enEuros ? redondear(filas.reduce((suma, fila) => suma + (fila.euros ?? 0), 0)) : null,
    },
  }
}

export interface FilaDetallePersona {
  mes: string
  /** Suma de todas las líneas del mes. */
  total: number
  /** Consumos del mes en el orden de la API (CPOs por código, pendientes al final). */
  lineas: ConsumoPersona[]
}

/** «Detalle de ejecución» de una persona en un año: los 12 meses (vacíos si no
 * hay consumos) con sus líneas y el total anual. */
export function calcularDetallePersona(
  consumos: readonly ConsumoPersona[],
  anio: number,
): { filas: FilaDetallePersona[]; total: number } {
  const filas = mesesDelAnio(anio).map((mes) => {
    const lineas = consumos.filter((consumo) => consumo.mes === mes)
    return { mes, total: sumarHoras(lineas), lineas }
  })
  return { filas, total: sumarHoras(filas.map((fila) => ({ horas: fila.total }))) }
}

/** Suma redondeada a 2 decimales, sin restos de coma flotante. */
export function sumarHoras(lista: readonly { horas: number }[]): number {
  return Math.round(lista.reduce((total, { horas }) => total + horas * 100, 0)) / 100
}

/** Porcentaje consumido para la barra, entre 0 y 100. */
export function porcentajeConsumido(horas: number, consumidas: number): number {
  if (horas <= 0) return consumidas > 0 ? 100 : 0
  return Math.min(100, Math.max(0, (consumidas / horas) * 100))
}

export interface GrupoMes<T> {
  mes: string
  elementos: T[]
  total: number
}

/** Agrupa por mes consecutivo, en el orden de entrada (la API ya los da por mes
 * descendente), con el total de horas de cada mes. */
export function agruparPorMes<T extends { mes: string; horas: number }>(
  elementos: readonly T[],
): GrupoMes<T>[] {
  const grupos: GrupoMes<T>[] = []
  for (const elemento of elementos) {
    const ultimo = grupos[grupos.length - 1]
    if (ultimo && ultimo.mes === elemento.mes) ultimo.elementos.push(elemento)
    else grupos.push({ mes: elemento.mes, elementos: [elemento], total: 0 })
  }
  for (const grupo of grupos) grupo.total = sumarHoras(grupo.elementos)
  return grupos
}
