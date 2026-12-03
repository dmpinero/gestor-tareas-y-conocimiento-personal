import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { listarConsumosPersona, listarCposPersona, listarPersonas } from '@/api/personas'
import type { ConsumoPersona, CpoPersona } from '@/api/tipos'
import VistaPersona from '../VistaPersona.vue'

vi.mock('@/api/personas', () => ({
  listarPersonas: vi.fn<() => Promise<unknown>>(),
  listarConsumosPersona: vi.fn<(id: number) => Promise<unknown>>(),
  listarCposPersona: vi.fn<(id: number) => Promise<unknown>>(),
}))

const SERVICIO = { id: 5, cliente: 'Acme', nombre: 'Hosting' }
const CPO_A = { id: 7, codigo: 'CPO-A', horas: 40, tarifa: 50, servicio: SERVICIO }
const CPO_B = { id: 8, codigo: 'CPO-B', horas: 10, tarifa: null, servicio: SERVICIO }
const CONSUMOS: ConsumoPersona[] = [
  {
    id: 1,
    mes: '2026-11',
    horas: 10.5,
    pendiente: false,
    servicio: SERVICIO,
    cpo: { ...CPO_A, horas_restantes_fin_mes: 21.5 },
  },
  {
    id: 2,
    mes: '2026-11',
    horas: 4.25,
    pendiente: false,
    servicio: SERVICIO,
    cpo: { ...CPO_B, horas_restantes_fin_mes: -1.75 },
  },
  { id: 3, mes: '2026-11', horas: 2, pendiente: true, servicio: SERVICIO, cpo: null },
  {
    id: 4,
    mes: '2026-10',
    horas: 8,
    pendiente: false,
    servicio: SERVICIO,
    cpo: { ...CPO_A, horas_restantes_fin_mes: 32 },
  },
  {
    id: 5,
    mes: '2025-06',
    horas: 3,
    pendiente: false,
    servicio: SERVICIO,
    cpo: { ...CPO_B, horas_restantes_fin_mes: 7 },
  },
]
const CPOS: CpoPersona[] = [
  {
    id: 7,
    codigo: 'CPO-A',
    horas: 40,
    servicio: SERVICIO,
    personas: [{ id: 1, nombre: 'Ana Pérez Gil' }],
    horas_consumidas: 18.5,
    horas_restantes: 21.5,
    excedida: false,
    descripcion: 'Soporte',
    tarifa: 50,
    facturado: 500,
    observaciones: null,
    importe: 2000,
    pendiente_facturar: 1500,
    horas_persona: 18.5,
  },
  {
    id: 8,
    codigo: 'CPO-B',
    horas: 10,
    servicio: SERVICIO,
    personas: [{ id: 1, nombre: 'Ana Pérez Gil' }],
    horas_consumidas: 11.75,
    horas_restantes: -1.75,
    excedida: true,
    descripcion: null,
    tarifa: null,
    facturado: 0,
    observaciones: null,
    importe: null,
    pendiente_facturar: null,
    horas_persona: 7.25,
  },
]

function celdas(fila: { findAll: (s: string) => { text: () => string }[] }): string[] {
  return fila.findAll('th, td').map((c) => c.text())
}

let contenedor: VueWrapper | undefined

async function montar(id = '1'): Promise<VueWrapper> {
  const enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/personas', component: { template: '<div />' } },
      { path: '/personas/:id', component: VistaPersona, props: true },
      { path: '/cpos/:id', component: { template: '<div />' } },
      { path: '/servicios/:id', component: { template: '<div />' } },
    ],
  })
  await enrutador.push(`/personas/${id}`)
  contenedor = mount(VistaPersona, {
    props: { id },
    global: { plugins: [createPinia(), enrutador] },
  })
  await flushPromises()
  return contenedor
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 11, 2, 10, 0, 0))
  vi.clearAllMocks()
  vi.mocked(listarCposPersona).mockResolvedValue(structuredClone(CPOS))
  vi.mocked(listarPersonas).mockResolvedValue([{ id: 1, nombre: 'Ana Pérez Gil' }])
  vi.mocked(listarConsumosPersona).mockResolvedValue(structuredClone(CONSUMOS))
})

afterEach(() => {
  vi.useRealTimers()
  contenedor?.unmount()
  contenedor = undefined
})

describe('VistaPersona', () => {
  it('muestra sus CPOs con los datos económicos y las horas de la persona', async () => {
    const vista = await montar()

    expect(listarCposPersona).toHaveBeenCalledWith(1)
    expect(vista.get('h2').text()).toBe('Ana Pérez Gil')
    const filas = vista.findAll('table[data-testid="cpos-persona"] tbody tr').map(celdas)
    expect(filas).toEqual([
      [
        'CPO-A',
        'Soporte',
        'Acme – Hosting',
        '40',
        '50,00 €',
        '2000,00 €',
        '500,00 €',
        '1500,00 €',
        '18,5',
      ],
      ['CPO-B', '', 'Acme – Hosting', '10', '—', '—', '0,00 €', '—', '7,25'],
    ])
    expect(vista.get('table[data-testid="cpos-persona"] tbody a').attributes('href')).toBe(
      '/cpos/7',
    )
  })

  it('detalle de ejecución del año actual: 12 meses, líneas de CPO y «Pdte CPO»', async () => {
    const vista = await montar()

    expect(listarConsumosPersona).toHaveBeenCalledWith(1)
    expect((vista.get('#anio-persona').element as HTMLSelectElement).value).toBe('2026')
    expect(vista.findAll('#anio-persona option').map((o) => o.text())).toEqual(['2026', '2025'])
    const tabla = vista.get('table[data-testid="detalle-persona"]')
    expect(tabla.findAll('thead th').map((c) => c.text())).toEqual([
      'Mes 2026',
      'Horas mes',
      'Código CPO',
      'Horas CPO',
      'H. incurridas',
      'H. pendientes',
      'Servicio',
    ])
    expect(
      tabla.findAll('tbody tr[data-mes-persona]').map((f) => f.attributes('data-mes-persona')),
    ).toEqual(expect.arrayContaining(['2026-01', '2026-12']))
    const enero = tabla.findAll('tr[data-mes-persona="2026-01"]')
    expect(enero.map(celdas)).toEqual([['Enero', '', '', '', '', '', '']])
    const noviembre = tabla.findAll('tr[data-mes-persona="2026-11"]')
    expect(noviembre.map(celdas)).toEqual([
      ['Noviembre', '16,75', 'CPO-A', '40', '10,5', '21,5', 'Acme – Hosting'],
      ['CPO-B', '10', '4,25', '-1,75', 'Acme – Hosting'],
      ['Pdte CPO', '', '2', '', 'Acme – Hosting'],
    ])
    expect(noviembre[1]!.findAll('td')[3]!.classes()).toContain('text-destructive')
    expect(celdas(tabla.get('tfoot tr'))).toEqual(['Total 2026', '24,75', ''])
  })

  it('el selector de año cambia el detalle', async () => {
    const vista = await montar()

    await vista.get('#anio-persona').setValue('2025')

    const tabla = vista.get('table[data-testid="detalle-persona"]')
    expect(tabla.findAll('tr[data-mes-persona="2025-06"]').map(celdas)).toEqual([
      ['Junio', '3', 'CPO-B', '10', '3', '7', 'Acme – Hosting'],
    ])
    expect(celdas(tabla.get('tfoot tr'))).toEqual(['Total 2025', '3', ''])
  })

  it('sin CPOs ni consumos lo indica y muestra los meses vacíos', async () => {
    vi.mocked(listarConsumosPersona).mockResolvedValue([])
    vi.mocked(listarCposPersona).mockResolvedValue([])
    const vista = await montar()

    expect(vista.text()).toContain('No está en ninguna CPO.')
    expect(vista.findAll('table[data-testid="detalle-persona"] tbody tr')).toHaveLength(12)
  })

  it('una persona inexistente muestra «Persona no encontrada»', async () => {
    vi.mocked(listarConsumosPersona).mockRejectedValue(new ErrorApi(404, 'Persona no encontrada'))
    const vista = await montar('99')

    expect(vista.get('h2').text()).toBe('Persona no encontrada')
  })

  it('si la API falla muestra el error', async () => {
    vi.mocked(listarConsumosPersona).mockRejectedValue(new ErrorApi(500, 'Caída'))
    const vista = await montar()

    expect(vista.get('[role="alert"]').text()).toBe('Caída')
  })
})
