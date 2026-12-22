import { describe, expect, it } from 'vitest'

import type { ConsumoPendiente, CpoDetalle } from '@/api/tipos'
import { calcularVisionEconomica } from '@/lib/visionEconomica'

// Visión económica de un servicio (la Excel «Visión global»): lista de CPOs con
// importe, facturado y pendiente, y detalle mensual en el que lo incurrido en
// una CPO se factura ese mes (horas × tarifa). Las horas sin CPO («Pdte CPO»)
// quedan pendientes de facturar.
const SERGIO = { id: 32, nombre: 'Sergio González Miranda' }
const ANA = { id: 33, nombre: 'Ana' }
const SERVICIO = { id: 2, cliente: 'AXAS', nombre: 'AXAS0027 Perfil PMO' }

function cpo(datos: Partial<CpoDetalle> & Pick<CpoDetalle, 'id' | 'codigo' | 'horas'>): CpoDetalle {
  const consumos = datos.consumos ?? []
  const consumidas = consumos.reduce((total, c) => total + c.horas, 0)
  const tarifa = datos.tarifa === undefined ? 47.5 : datos.tarifa
  const importe = tarifa === null ? null : datos.horas * tarifa
  const facturado = datos.facturado ?? 0
  return {
    servicio: SERVICIO,
    personas: [SERGIO],
    horas_consumidas: consumidas,
    horas_restantes: datos.horas - consumidas,
    excedida: consumidas > datos.horas,
    descripcion: null,
    observaciones: null,
    importe,
    pendiente_facturar: importe === null ? null : importe - facturado,
    ...datos,
    tarifa,
    facturado,
    consumos,
  }
}

const CPO_1 = cpo({
  id: 2,
  codigo: 'CPO00580512',
  horas: 816,
  descripcion: '26089 Bolsa Horas EB Acceleration',
  facturado: 38760,
  // Como la API: por mes descendente.
  consumos: [
    { id: 3, persona: SERGIO, mes: '2026-09', horas: 176 },
    { id: 2, persona: SERGIO, mes: '2026-08', horas: 168 },
    { id: 1, persona: SERGIO, mes: '2026-07', horas: 160 },
  ],
})

const CPO_2 = cpo({
  id: 3,
  codigo: 'CPO00618640',
  horas: 560,
  consumos: [
    { id: 5, persona: ANA, mes: '2026-09', horas: 40 },
    { id: 4, persona: SERGIO, mes: '2026-09', horas: 32 },
  ],
})

const PENDIENTES: ConsumoPendiente[] = [
  { id: 9, persona: SERGIO, mes: '2026-10', horas: 100 },
  { id: 8, persona: ANA, mes: '2026-10', horas: 20 },
]

describe('calcularVisionEconomica', () => {
  it('lista las CPOs con importe, facturado y pendiente, y sus totales', () => {
    const vision = calcularVisionEconomica([CPO_2, CPO_1], [])

    expect(
      vision.cpos.map((c) => [
        c.codigo,
        c.descripcion,
        c.horas,
        c.importe,
        c.facturado,
        c.pendiente,
      ]),
    ).toEqual([
      ['CPO00580512', '26089 Bolsa Horas EB Acceleration', 816, 38760, 38760, 0],
      ['CPO00618640', null, 560, 26600, 0, 26600],
    ])
    expect(vision.totalesCpos).toEqual({ importe: 65360, facturado: 38760, pendiente: 26600 })
  })

  it('cada mes factura lo incurrido en cada CPO y acumula por CPO', () => {
    const vision = calcularVisionEconomica([CPO_1], [])

    expect(
      vision.meses.map((f) => [
        f.mes,
        f.codigoCpo,
        f.horasCpo,
        f.incurridas,
        f.horasPendientesCpo,
        f.facturadoMes,
        f.facturadoAcumulado,
        f.pendienteFacturar,
      ]),
    ).toEqual([
      ['2026-07', 'CPO00580512', 816, 160, 656, 7600, 7600, 31160],
      ['2026-08', 'CPO00580512', 816, 168, 488, 7980, 15580, 23180],
      ['2026-09', 'CPO00580512', 816, 176, 312, 8360, 23940, 14820],
    ])
  })

  it('suma las horas de todas las personas de una CPO en el mes y ordena por mes y código', () => {
    const vision = calcularVisionEconomica([CPO_2, CPO_1], [])

    expect(vision.meses.map((f) => [f.mes, f.codigoCpo, f.incurridas, f.facturadoMes])).toEqual([
      ['2026-07', 'CPO00580512', 160, 7600],
      ['2026-08', 'CPO00580512', 168, 7980],
      ['2026-09', 'CPO00580512', 176, 8360],
      ['2026-09', 'CPO00618640', 72, 3420],
    ])
  })

  it('las horas sin CPO de un mes van en una fila pendiente, sin facturar', () => {
    const vision = calcularVisionEconomica([CPO_1], PENDIENTES)

    const ultima = vision.meses[vision.meses.length - 1]
    expect(ultima).toMatchObject({
      mes: '2026-10',
      codigoCpo: null,
      incurridas: 120,
      horasCpo: null,
      horasPendientesCpo: null,
      facturadoMes: null,
      facturadoAcumulado: null,
      pendienteFacturar: null,
    })
    expect(vision.totalesMeses).toEqual({
      incurridas: 624,
      facturado: 23940,
      horasSinCpo: 120,
    })
  })

  it('una CPO sin tarifa no tiene importes', () => {
    const sinTarifa = cpo({
      id: 4,
      codigo: 'CPO-X',
      horas: 10,
      tarifa: null,
      consumos: [{ id: 7, persona: SERGIO, mes: '2026-07', horas: 4 }],
    })

    const vision = calcularVisionEconomica([sinTarifa], [])

    expect(vision.cpos[0]).toMatchObject({ importe: null, pendiente: null, facturado: 0 })
    expect(vision.totalesCpos).toEqual({ importe: 0, facturado: 0, pendiente: 0 })
    expect(vision.meses[0]).toMatchObject({
      incurridas: 4,
      horasPendientesCpo: 6,
      facturadoMes: null,
      facturadoAcumulado: null,
      pendienteFacturar: null,
    })
  })

  it('redondea los importes a céntimos', () => {
    const decimal = cpo({
      id: 5,
      codigo: 'CPO-D',
      horas: 10,
      tarifa: 33.33,
      consumos: [{ id: 8, persona: SERGIO, mes: '2026-07', horas: 1.5 }],
    })

    expect(calcularVisionEconomica([decimal], []).meses[0]!.facturadoMes).toBe(50)
  })
})
