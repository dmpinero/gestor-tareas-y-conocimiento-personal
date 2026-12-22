import type { ConsumoPendiente, CpoDetalle } from '@/api/tipos'

// Visión económica de un servicio, como la Excel «Visión global»: la lista de
// CPOs con su importe, lo facturado (el dato que se escribe en cada CPO) y lo
// pendiente, y el detalle mensual. En el detalle, las horas incurridas en una
// CPO se facturan ese mes (horas × tarifa); las horas sin CPO («Pdte CPO»)
// quedan pendientes de facturar hasta que se asignen a una.

export interface FilaCpoVision {
  id: number
  codigo: string
  descripcion: string | null
  horas: number
  importe: number | null
  facturado: number
  pendiente: number | null
}

export interface FilaMesVision {
  mes: string
  /** `null` en la fila de horas sin CPO del mes. */
  idCpo: number | null
  codigoCpo: string | null
  horasCpo: number | null
  incurridas: number
  /** Horas que le quedan a la CPO al terminar el mes. */
  horasPendientesCpo: number | null
  facturadoMes: number | null
  /** Facturado de esa CPO hasta ese mes, incluido. */
  facturadoAcumulado: number | null
  /** Importe de la CPO menos su facturado acumulado. */
  pendienteFacturar: number | null
}

export interface VisionEconomica {
  cpos: FilaCpoVision[]
  totalesCpos: { importe: number; facturado: number; pendiente: number }
  meses: FilaMesVision[]
  totalesMeses: { incurridas: number; facturado: number; horasSinCpo: number }
}

/** Céntimos de un importe o unas horas (2 decimales como mucho). */
function centesimas(valor: number): number {
  return Math.round(valor * 100)
}

/** Horas × tarifa en euros, redondeado a céntimos con la mitad hacia arriba
 * (como el importe que calcula la API). */
function multiplicar(horas: number, tarifa: number): number {
  return Math.round((centesimas(horas) * centesimas(tarifa)) / 100) / 100
}

function sumar(valores: readonly number[]): number {
  return valores.reduce((total, valor) => total + centesimas(valor), 0) / 100
}

function compararTexto(a: string, b: string): number {
  return a.localeCompare(b, 'es', { sensitivity: 'base' })
}

function filasDeCpo(cpo: CpoDetalle): FilaMesVision[] {
  const horasPorMes = new Map<string, number[]>()
  for (const consumo of cpo.consumos) {
    horasPorMes.set(consumo.mes, [...(horasPorMes.get(consumo.mes) ?? []), consumo.horas])
  }
  let consumidas = 0
  let acumulado = 0
  return [...horasPorMes.keys()].sort().map((mes) => {
    const incurridas = sumar(horasPorMes.get(mes) ?? [])
    consumidas = sumar([consumidas, incurridas])
    const facturadoMes = cpo.tarifa === null ? null : multiplicar(incurridas, cpo.tarifa)
    if (facturadoMes !== null) acumulado = sumar([acumulado, facturadoMes])
    return {
      mes,
      idCpo: cpo.id,
      codigoCpo: cpo.codigo,
      horasCpo: cpo.horas,
      incurridas,
      horasPendientesCpo: sumar([cpo.horas, -consumidas]),
      facturadoMes,
      facturadoAcumulado: facturadoMes === null ? null : acumulado,
      pendienteFacturar: cpo.importe === null ? null : sumar([cpo.importe, -acumulado]),
    }
  })
}

function filasSinCpo(pendientes: readonly ConsumoPendiente[]): FilaMesVision[] {
  const horasPorMes = new Map<string, number[]>()
  for (const pendiente of pendientes) {
    horasPorMes.set(pendiente.mes, [...(horasPorMes.get(pendiente.mes) ?? []), pendiente.horas])
  }
  return [...horasPorMes].map(([mes, horas]) => ({
    mes,
    idCpo: null,
    codigoCpo: null,
    horasCpo: null,
    incurridas: sumar(horas),
    horasPendientesCpo: null,
    facturadoMes: null,
    facturadoAcumulado: null,
    pendienteFacturar: null,
  }))
}

/** Por mes ascendente; dentro del mes, las CPOs por código y al final las
 * horas sin CPO. */
function compararFilas(a: FilaMesVision, b: FilaMesVision): number {
  if (a.mes !== b.mes) return a.mes < b.mes ? -1 : 1
  if (a.codigoCpo === null) return b.codigoCpo === null ? 0 : 1
  if (b.codigoCpo === null) return -1
  return compararTexto(a.codigoCpo, b.codigoCpo)
}

export function calcularVisionEconomica(
  cpos: readonly CpoDetalle[],
  pendientes: readonly ConsumoPendiente[],
): VisionEconomica {
  const ordenadas = [...cpos].sort((a, b) => compararTexto(a.codigo, b.codigo))
  const filasCpos = ordenadas.map((cpo) => ({
    id: cpo.id,
    codigo: cpo.codigo,
    descripcion: cpo.descripcion,
    horas: cpo.horas,
    importe: cpo.importe,
    facturado: cpo.facturado,
    pendiente: cpo.pendiente_facturar,
  }))
  const meses = [...ordenadas.flatMap(filasDeCpo), ...filasSinCpo(pendientes)].sort(compararFilas)
  const sinCpo = meses.filter((fila) => fila.idCpo === null)
  return {
    cpos: filasCpos,
    totalesCpos: {
      importe: sumar(filasCpos.map((c) => c.importe ?? 0)),
      facturado: sumar(filasCpos.map((c) => c.facturado)),
      pendiente: sumar(filasCpos.map((c) => c.pendiente ?? 0)),
    },
    meses,
    totalesMeses: {
      incurridas: sumar(meses.map((f) => f.incurridas)),
      facturado: sumar(meses.map((f) => f.facturadoMes ?? 0)),
      horasSinCpo: sumar(sinCpo.map((f) => f.incurridas)),
    },
  }
}
