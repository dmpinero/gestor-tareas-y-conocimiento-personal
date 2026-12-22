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

function codigos(vista: VueWrapper): string[] {
  return vista.findAll('tr[data-cpo]').map((fila) => fila.get('td').text())
}

function cabecera(vista: VueWrapper, titulo: string) {
  const th = vista.findAll('thead th').find((celda) => celda.text() === titulo)
  if (!th) throw new Error(`No hay columna "${titulo}"`)
  return th
}

async function ordenar(vista: VueWrapper, titulo: string): Promise<void> {
  await cabecera(vista, titulo).get('button').trigger('click')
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

  it('la tabla es la común, con el código fijo al desplazar y ordenada por servicio', async () => {
    const vista = await montar()

    expect(vista.find('[data-tabla-datos] table[aria-label="CPOs"]').exists()).toBe(true)
    expect(vista.get('thead th').classes()).toContain('sticky')
    expect(vista.get('tr[data-cpo] td').classes()).toContain('sticky')
    expect(vista.get('[data-contador]').text()).toBe('2 CPOs')
    expect(cabecera(vista, 'Servicio').attributes('aria-sort')).toBe('ascending')
    expect(vista.get('tr[data-cpo] td:nth-child(5) span').classes()).not.toContain(
      'text-destructive',
    )
    expect(vista.findAll('tr[data-cpo]')[1]!.get('td:nth-child(5) span').classes()).toContain(
      'text-destructive',
    )
  })

  it('busca por código y servicio, con el contador', async () => {
    const vista = await montar()

    await vista.get('input[type="search"]').setValue('cpo-b')
    expect(codigos(vista)).toEqual(['CPO-B'])
    expect(vista.get('[data-contador]').text()).toBe('1 de 2 CPOs')

    await vista.get('input[type="search"]').setValue('nada')
    expect(vista.get('[data-sin-resultados]').text()).toContain('Ninguna CPO coincide con «nada».')
  })

  it('ordena por cada columna, con los valores vacíos al final', async () => {
    const vista = await montar()

    await ordenar(vista, 'Código')
    expect(codigos(vista)).toEqual(['CPO-A', 'CPO-B'])
    await ordenar(vista, 'Código')
    expect(codigos(vista)).toEqual(['CPO-B', 'CPO-A'])

    await ordenar(vista, 'Horas')
    expect(codigos(vista)).toEqual(['CPO-B', 'CPO-A'])
    await ordenar(vista, 'Consumidas')
    expect(codigos(vista)).toEqual(['CPO-B', 'CPO-A'])
    await ordenar(vista, 'Restantes')
    expect(codigos(vista)).toEqual(['CPO-B', 'CPO-A'])
    await ordenar(vista, 'Facturado')
    expect(codigos(vista)).toEqual(['CPO-B', 'CPO-A'])
    await ordenar(vista, 'Estado')
    expect(codigos(vista)).toEqual(['CPO-A', 'CPO-B'])

    // Sin importe ni pendiente (sin tarifa) queda al final en los dos sentidos.
    for (const columna of ['Importe', 'Pendiente de facturar']) {
      await ordenar(vista, columna)
      expect(codigos(vista)).toEqual(['CPO-A', 'CPO-B'])
      await ordenar(vista, columna)
      expect(codigos(vista)).toEqual(['CPO-A', 'CPO-B'])
    }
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
