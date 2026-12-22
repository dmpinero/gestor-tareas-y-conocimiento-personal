import { describe, expect, it } from 'vitest'

import type { ConsumoPersona, CpoDetalle } from '@/api/tipos'
import {
  agruparPorMes,
  aniosDisponibles,
  calcularDetallePersona,
  calcularMatrizCpo,
  colocarCpo,
  ERROR_FACTURADO,
  ERROR_TARIFA,
  formatearEuros,
  mesesDelAnio,
  ERROR_CODIGO_CPO_LARGO,
  ERROR_CODIGO_CPO_OBLIGATORIO,
  ERROR_HORAS,
  ERROR_PERSONAS_CPO,
  formatearHoras,
  formatearMes,
  MAX_HORAS_CONSUMO,
  MAX_HORAS_CPO,
  porcentajeConsumido,
  sumarHoras,
  validarCpo,
  validarHoras,
  validarNombrePersona,
} from '../cpos'

describe('formatearHoras', () => {
  it.each([
    [12, '12'],
    [12.5, '12,5'],
    [0.25, '0,25'],
    [-3.5, '-3,5'],
    [1.005, '1,01'],
  ])('%s → %s', (horas, texto) => {
    expect(formatearHoras(horas)).toBe(texto)
  })
})

describe('formatearMes', () => {
  it('muestra el nombre del mes y el año', () => {
    expect(formatearMes('2026-11')).toBe('Noviembre de 2026')
    expect(formatearMes('2025-01')).toBe('Enero de 2025')
  })

  it('un texto que no es un mes se muestra tal cual', () => {
    expect(formatearMes('otro')).toBe('otro')
  })
})

describe('validarHoras', () => {
  it.each([
    ['10', 10],
    [' 7,5 ', 7.5],
    ['0.01', 0.01],
    [8.25, 8.25],
  ])('acepta %s', (valor, horas) => {
    expect(validarHoras(valor, MAX_HORAS_CPO)).toEqual({ horas })
  })

  it.each(['', '0', '-1', 'abc', '1.234', null, undefined])('rechaza %s', (valor) => {
    expect(validarHoras(valor, MAX_HORAS_CPO)).toEqual({ error: ERROR_HORAS })
  })

  it('rechaza las que superan el máximo', () => {
    expect(validarHoras('10000', MAX_HORAS_CONSUMO)).toEqual({
      error: 'Las horas no pueden superar 9999,99.',
    })
    expect(validarHoras('9999.99', MAX_HORAS_CONSUMO)).toEqual({ horas: 9999.99 })
  })
})

describe('validarNombrePersona', () => {
  it('recorta el nombre', () => {
    expect(validarNombrePersona('  Ana Pérez Gil ')).toEqual({ nombre: 'Ana Pérez Gil' })
  })

  it('exige el nombre y limita a 100 caracteres', () => {
    expect(validarNombrePersona('   ')).toEqual({ error: 'El nombre es obligatorio.' })
    expect(validarNombrePersona('x'.repeat(101))).toEqual({
      error: 'El nombre no puede superar los 100 caracteres.',
    })
    expect(validarNombrePersona('x'.repeat(100))).toEqual({ nombre: 'x'.repeat(100) })
  })
})

describe('validarCpo', () => {
  it('devuelve los datos recortados y las personas sin repetir', () => {
    expect(validarCpo({ codigo: ' CPO-1 ', horas: '100,5', personas: [2, 1, 2] })).toEqual({
      datos: {
        codigo: 'CPO-1',
        horas: 100.5,
        personas: [2, 1],
        descripcion: null,
        tarifa: null,
        facturado: 0,
        observaciones: null,
      },
    })
  })

  it('valida y normaliza los datos económicos', () => {
    expect(
      validarCpo({
        codigo: 'CPO-1',
        horas: '10',
        personas: [1],
        descripcion: '  Soporte  ',
        tarifa: '45,5',
        facturado: '100,25',
        observaciones: ' ',
      }),
    ).toEqual({
      datos: {
        codigo: 'CPO-1',
        horas: 10,
        personas: [1],
        descripcion: 'Soporte',
        tarifa: 45.5,
        facturado: 100.25,
        observaciones: null,
      },
    })
    expect(
      validarCpo({
        codigo: 'CPO-1',
        horas: '10',
        personas: [1],
        descripcion: 'x'.repeat(501),
        tarifa: '0',
        facturado: '-1',
        observaciones: 'x'.repeat(2001),
      }),
    ).toEqual({
      errores: {
        descripcion: 'La descripción no puede superar los 500 caracteres.',
        tarifa: ERROR_TARIFA,
        facturado: ERROR_FACTURADO,
        observaciones: 'Las observaciones no pueden superar los 2000 caracteres.',
      },
    })
    expect(
      validarCpo({ codigo: 'C', horas: '1', personas: [1], tarifa: '10000', facturado: '' }),
    ).toEqual({ errores: { tarifa: 'La tarifa no puede superar 9999,99.' } })
  })

  it('devuelve el error de cada campo no válido', () => {
    expect(validarCpo({ codigo: ' ', horas: '0', personas: [] })).toEqual({
      errores: {
        codigo: ERROR_CODIGO_CPO_OBLIGATORIO,
        horas: ERROR_HORAS,
        personas: ERROR_PERSONAS_CPO,
      },
    })
    expect(validarCpo({ codigo: 'x'.repeat(51), horas: '1', personas: [1] })).toEqual({
      errores: { codigo: ERROR_CODIGO_CPO_LARGO },
    })
  })
})

describe('sumarHoras y porcentajeConsumido', () => {
  it('suma sin errores de coma flotante', () => {
    expect(sumarHoras([{ horas: 0.1 }, { horas: 0.2 }])).toBe(0.3)
    expect(sumarHoras([])).toBe(0)
  })

  it('el porcentaje va de 0 a 100', () => {
    expect(porcentajeConsumido(100, 25)).toBe(25)
    expect(porcentajeConsumido(100, 150)).toBe(100)
    expect(porcentajeConsumido(0, 0)).toBe(0)
  })
})

describe('agruparPorMes', () => {
  it('agrupa conservando el orden de entrada', () => {
    const lista = [
      { mes: '2026-11', horas: 1 },
      { mes: '2026-11', horas: 2 },
      { mes: '2026-10', horas: 3 },
    ]
    expect(agruparPorMes(lista)).toEqual([
      { mes: '2026-11', elementos: [lista[0], lista[1]], total: 3 },
      { mes: '2026-10', elementos: [lista[2]], total: 3 },
    ])
  })
})

describe('formatearEuros', () => {
  it.each([
    [1234.5, '1234,50 €'],
    [0, '0,00 €'],
    [-37.125, '-37,13 €'],
    [12345.5, '12.345,50 €'],
  ])('%s → %s', (importe, texto) => {
    expect(formatearEuros(importe)).toBe(texto)
  })
})

describe('colocarCpo', () => {
  it('quita los consumos y deja la lista ordenada por código', () => {
    const base = {
      horas: 1,
      servicio: { id: 1, cliente: 'A', nombre: 'B' },
      personas: [],
      horas_consumidas: 0,
      horas_restantes: 1,
      excedida: false,
      descripcion: null,
      tarifa: null,
      facturado: 0,
      observaciones: null,
      importe: null,
      pendiente_facturar: null,
    }
    const lista = [
      { ...base, id: 1, codigo: 'b' },
      { ...base, id: 2, codigo: 'C' },
    ]
    const nueva = colocarCpo(lista, { ...base, id: 3, codigo: 'A', consumos: [] })
    expect(nueva.map((c) => c.codigo)).toEqual(['A', 'b', 'C'])
    expect('consumos' in nueva[0]!).toBe(false)
    expect(
      colocarCpo(nueva, { ...base, id: 1, codigo: 'Z', consumos: [] }).map((c) => c.id),
    ).toEqual([3, 2, 1])
  })
})

describe('aniosDisponibles y mesesDelAnio', () => {
  it('el año anterior, el actual y el siguiente siempre, más los años con datos, de más reciente a más antiguo', () => {
    expect(aniosDisponibles([], 2026)).toEqual([2027, 2026, 2025])
    expect(aniosDisponibles(['2022-03', '2026-01', '2022-11'], 2026)).toEqual([
      2027, 2026, 2025, 2022,
    ])
    expect(aniosDisponibles(['2030-05'], 2026)).toEqual([2030, 2027, 2026, 2025])
  })

  it('los 12 meses del año', () => {
    const meses = mesesDelAnio(2026)
    expect(meses).toHaveLength(12)
    expect(meses[0]).toBe('2026-01')
    expect(meses[11]).toBe('2026-12')
  })
})

const ANA = { id: 1, nombre: 'Ana' }
const LUIS = { id: 2, nombre: 'Luis' }
const CPO_MATRIZ: CpoDetalle = {
  id: 7,
  codigo: 'CPO-A',
  horas: 20,
  servicio: { id: 5, cliente: 'Acme', nombre: 'Hosting' },
  personas: [ANA, LUIS],
  horas_consumidas: 23,
  horas_restantes: -3,
  excedida: true,
  descripcion: null,
  tarifa: 50,
  facturado: 0,
  observaciones: null,
  importe: 1000,
  pendiente_facturar: 1000,
  consumos: [
    { id: 11, persona: ANA, mes: '2026-02', horas: 10 },
    { id: 12, persona: LUIS, mes: '2026-02', horas: 2.5 },
    { id: 13, persona: ANA, mes: '2026-01', horas: 2 },
    { id: 14, persona: LUIS, mes: '2025-12', horas: 8.5 },
  ],
}

describe('calcularMatrizCpo', () => {
  it('con tarifa: € del mes y saldos en euros arrastrando los años anteriores', () => {
    const matriz = calcularMatrizCpo(CPO_MATRIZ, 2026)
    expect(matriz.enEuros).toBe(true)
    expect(matriz.personas).toEqual([ANA, LUIS])
    expect(matriz.filas).toHaveLength(12)
    const [enero, febrero, marzo] = matriz.filas
    expect(enero).toMatchObject({
      mes: '2026-01',
      total: 2,
      euros: 100,
      saldoInicio: 575,
      saldoFin: 475,
    })
    expect(enero!.celdas[1]?.id).toBe(13)
    expect(enero!.celdas[2]).toBeUndefined()
    expect(febrero).toMatchObject({ total: 12.5, euros: 625, saldoInicio: 475, saldoFin: -150 })
    expect(marzo).toMatchObject({ total: 0, euros: 0, saldoInicio: -150, saldoFin: -150 })
    expect(matriz.totales).toEqual({ porPersona: { 1: 12, 2: 2.5 }, total: 14.5, euros: 725 })
  })

  it('sin tarifa: sin € y saldos en horas', () => {
    const matriz = calcularMatrizCpo({ ...CPO_MATRIZ, tarifa: null, importe: null }, 2026)
    expect(matriz.enEuros).toBe(false)
    expect(matriz.filas[0]).toMatchObject({ euros: null, saldoInicio: 11.5, saldoFin: 9.5 })
    expect(matriz.filas[1]).toMatchObject({ saldoInicio: 9.5, saldoFin: -3 })
    expect(matriz.totales.euros).toBeNull()
  })
})

describe('calcularDetallePersona', () => {
  const servicio = { id: 5, cliente: 'Acme', nombre: 'Hosting' }
  const cpo = { id: 7, codigo: 'CPO-A', horas: 20, tarifa: null, servicio }
  const consumos: ConsumoPersona[] = [
    {
      id: 1,
      mes: '2026-03',
      horas: 4,
      pendiente: false,
      servicio,
      cpo: { ...cpo, horas_restantes_fin_mes: 6 },
    },
    { id: 2, mes: '2026-03', horas: 1.5, pendiente: true, servicio, cpo: null },
    {
      id: 3,
      mes: '2026-01',
      horas: 10,
      pendiente: false,
      servicio,
      cpo: { ...cpo, horas_restantes_fin_mes: 10 },
    },
    {
      id: 4,
      mes: '2025-12',
      horas: 3,
      pendiente: false,
      servicio,
      cpo: { ...cpo, horas_restantes_fin_mes: 20 },
    },
  ]

  it('los 12 meses del año con sus líneas en el orden de la API y el total', () => {
    const detalle = calcularDetallePersona(consumos, 2026)
    expect(detalle.filas.map((f) => f.mes)).toEqual(mesesDelAnio(2026))
    expect(detalle.filas[0]).toMatchObject({ total: 10 })
    expect(detalle.filas[0]!.lineas.map((l) => l.id)).toEqual([3])
    expect(detalle.filas[1]).toEqual({ mes: '2026-02', total: 0, lineas: [] })
    expect(detalle.filas[2]!.lineas.map((l) => l.id)).toEqual([1, 2])
    expect(detalle.filas[2]!.total).toBe(5.5)
    expect(detalle.total).toBe(15.5)
  })
})
