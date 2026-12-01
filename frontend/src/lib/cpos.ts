// Reglas y formatos de las personas, las CPOs y sus consumos. Las reglas son
// las mismas que aplica la API; validarlas aquí evita la ida y vuelta y deja el
// mensaje junto al campo.

export const MAX_NOMBRE_PERSONA = 100
export const MAX_CODIGO_CPO = 50
export const MAX_HORAS_CPO = 99999.99
export const MAX_HORAS_CONSUMO = 9999.99

export const ERROR_NOMBRE_PERSONA_OBLIGATORIO = 'El nombre es obligatorio.'
export const ERROR_NOMBRE_PERSONA_LARGO = `El nombre no puede superar los ${MAX_NOMBRE_PERSONA} caracteres.`
export const ERROR_CODIGO_CPO_OBLIGATORIO = 'El código es obligatorio.'
export const ERROR_CODIGO_CPO_LARGO = `El código no puede superar los ${MAX_CODIGO_CPO} caracteres.`
export const ERROR_HORAS = 'Las horas deben ser un número mayor que 0, con 2 decimales como mucho.'
export const ERROR_PERSONAS_CPO = 'Elige al menos una persona.'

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
  const texto = String(valor ?? '')
    .trim()
    .replace(',', '.')
  if (!/^\d+(\.\d{1,2})?$/.test(texto)) return { error: ERROR_HORAS }
  const horas = Number(texto)
  if (horas <= 0) return { error: ERROR_HORAS }
  if (horas > maximo) return { error: `Las horas no pueden superar ${formatearHoras(maximo)}.` }
  return { horas }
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
}

export interface ErroresCpo {
  codigo?: string
  horas?: string
  personas?: string
}

/** Datos de la CPO listos para la API, o el error de cada campo que no vale. */
export function validarCpo(
  formulario: FormularioCpo,
): { datos: { codigo: string; horas: number; personas: number[] } } | { errores: ErroresCpo } {
  const errores: ErroresCpo = {}
  const codigo = formulario.codigo.trim()
  if (!codigo) errores.codigo = ERROR_CODIGO_CPO_OBLIGATORIO
  else if (codigo.length > MAX_CODIGO_CPO) errores.codigo = ERROR_CODIGO_CPO_LARGO
  const horas = validarHoras(formulario.horas, MAX_HORAS_CPO)
  if ('error' in horas) errores.horas = horas.error
  const personas = [...new Set(formulario.personas)]
  if (personas.length === 0) errores.personas = ERROR_PERSONAS_CPO
  if (errores.codigo || errores.horas || errores.personas || 'error' in horas) return { errores }
  return { datos: { codigo, horas: horas.horas, personas } }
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
