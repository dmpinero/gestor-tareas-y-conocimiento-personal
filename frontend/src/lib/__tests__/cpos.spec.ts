import { describe, expect, it } from 'vitest'

import {
  agruparPorMes,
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
      datos: { codigo: 'CPO-1', horas: 100.5, personas: [2, 1] },
    })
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
