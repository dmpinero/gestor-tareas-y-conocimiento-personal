import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { listarConsumosPersona, listarPersonas } from '@/api/personas'
import type { ConsumoPersona } from '@/api/tipos'
import VistaPersona from '../VistaPersona.vue'

vi.mock('@/api/personas', () => ({
  listarPersonas: vi.fn<() => Promise<unknown>>(),
  listarConsumosPersona: vi.fn<(id: number) => Promise<unknown>>(),
}))

const SERVICIO = { id: 5, cliente: 'Acme', nombre: 'Hosting' }
const CONSUMOS: ConsumoPersona[] = [
  { id: 1, mes: '2026-11', horas: 10.5, cpo: { id: 7, codigo: 'CPO-A', servicio: SERVICIO } },
  { id: 2, mes: '2026-11', horas: 4.25, cpo: { id: 8, codigo: 'CPO-B', servicio: SERVICIO } },
  { id: 3, mes: '2026-10', horas: 8, cpo: { id: 7, codigo: 'CPO-A', servicio: SERVICIO } },
]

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
  vi.clearAllMocks()
  vi.mocked(listarPersonas).mockResolvedValue([{ id: 1, nombre: 'Ana Pérez Gil' }])
  vi.mocked(listarConsumosPersona).mockResolvedValue(structuredClone(CONSUMOS))
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
})

describe('VistaPersona', () => {
  it('muestra el histórico mes a mes con el total de cada mes y el general', async () => {
    const vista = await montar()

    expect(listarConsumosPersona).toHaveBeenCalledWith(1)
    expect(vista.get('h2').text()).toBe('Ana Pérez Gil')
    const meses = vista.findAll('[data-mes]')
    expect(meses.map((m) => m.get('h3').text())).toEqual(['Noviembre de 2026', 'Octubre de 2026'])
    const filas = meses[0]!.findAll('tbody tr').map((f) => f.findAll('td').map((c) => c.text()))
    expect(filas).toEqual([
      ['CPO-A', 'Acme – Hosting', '10,5'],
      ['CPO-B', 'Acme – Hosting', '4,25'],
    ])
    expect(meses[0]!.get('[data-testid="total-mes"]').text()).toBe('14,75')
    expect(meses[1]!.get('[data-testid="total-mes"]').text()).toBe('8')
    expect(vista.get('[data-testid="total-general"]').text()).toContain('22,75')
    expect(meses[0]!.get('tbody a').attributes('href')).toBe('/cpos/7')
  })

  it('sin consumos lo indica', async () => {
    vi.mocked(listarConsumosPersona).mockResolvedValue([])
    const vista = await montar()

    expect(vista.text()).toContain('Todavía no hay consumos.')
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
