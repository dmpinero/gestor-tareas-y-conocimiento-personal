import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { listarCpos } from '@/api/cpos'
import type { CpoResumen } from '@/api/tipos'
import VistaCpos from '../VistaCpos.vue'

vi.mock('@/api/cpos', () => ({ listarCpos: vi.fn<() => Promise<unknown>>() }))

const SERVICIO = { id: 5, cliente: 'Acme', nombre: 'Hosting' }
const CPOS: CpoResumen[] = [
  {
    id: 7,
    codigo: 'CPO-A',
    horas: 100,
    servicio: SERVICIO,
    personas: [{ id: 1, nombre: 'Ana' }],
    horas_consumidas: 40.5,
    horas_restantes: 59.5,
    excedida: false,
    descripcion: null,
    tarifa: 50,
    facturado: 1000,
    observaciones: null,
    importe: 5000,
    pendiente_facturar: 4000,
  },
  {
    id: 8,
    codigo: 'CPO-B',
    horas: 10,
    servicio: SERVICIO,
    personas: [{ id: 1, nombre: 'Ana' }],
    horas_consumidas: 12,
    horas_restantes: -2,
    excedida: true,
    descripcion: null,
    tarifa: null,
    facturado: 0,
    observaciones: null,
    importe: null,
    pendiente_facturar: null,
  },
]

let contenedor: VueWrapper | undefined

async function montar(): Promise<VueWrapper> {
  const enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/cpos', component: VistaCpos },
      { path: '/cpos/:id', component: { template: '<div />' } },
      { path: '/servicios/:id', component: { template: '<div />' } },
    ],
  })
  await enrutador.push('/cpos')
  contenedor = mount(VistaCpos, { global: { plugins: [enrutador] } })
  await flushPromises()
  return contenedor
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(listarCpos).mockResolvedValue(structuredClone(CPOS))
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
})

describe('VistaCpos', () => {
  it('lista todas las CPOs con servicio, horas, consumidas, restantes, datos económicos y excedida', async () => {
    const vista = await montar()

    expect(vista.get('h2').text()).toBe('CPOs')
    const filas = vista.findAll('tr[data-cpo]').map((f) => f.findAll('td').map((c) => c.text()))
    expect(filas).toEqual([
      ['CPO-A', 'Acme – Hosting', '100', '40,5', '59,5', '5000,00 €', '1000,00 €', '4000,00 €', ''],
      ['CPO-B', 'Acme – Hosting', '10', '12', '-2', '—', '0,00 €', '—', 'Excedida'],
    ])
    expect(vista.get('tr[data-cpo] a').attributes('href')).toBe('/cpos/7')
  })

  it('como en «Mi trabajo», la tabla va en su superficie con el código fijo al desplazar', async () => {
    const vista = await montar()

    expect(vista.find('[data-testid="superficie-cpos"] table[aria-label="CPOs"]').exists()).toBe(
      true,
    )
    expect(vista.get('thead th').classes()).toContain('sticky')
    expect(vista.get('tr[data-cpo] td').classes()).toContain('sticky')
  })

  it('sin CPOs lo indica', async () => {
    vi.mocked(listarCpos).mockResolvedValue([])
    const vista = await montar()

    expect(vista.text()).toContain('Todavía no hay CPOs.')
  })

  it('si la API falla muestra el error', async () => {
    vi.mocked(listarCpos).mockRejectedValue(new ErrorApi(500, 'Caída'))
    const vista = await montar()

    expect(vista.get('[role="alert"]').text()).toBe('Caída')
  })
})
