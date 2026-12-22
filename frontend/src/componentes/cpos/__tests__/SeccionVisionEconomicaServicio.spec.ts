import { flushPromises, mount, RouterLinkStub, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { obtenerCpo } from '@/api/cpos'
import type { ConsumoPendiente, CpoDetalle, CpoResumen } from '@/api/tipos'
import SeccionVisionEconomicaServicio from '../SeccionVisionEconomicaServicio.vue'

vi.mock('@/api/cpos', () => ({
  obtenerCpo: vi.fn<(id: number) => Promise<unknown>>(),
}))

const SERGIO = { id: 32, nombre: 'Sergio González Miranda' }
const SERVICIO = { id: 2, cliente: 'AXAS', nombre: 'AXAS0027 Perfil PMO' }

const CPO: CpoDetalle = {
  id: 2,
  codigo: 'CPO00580512',
  horas: 816,
  servicio: SERVICIO,
  personas: [SERGIO],
  horas_consumidas: 328,
  horas_restantes: 488,
  excedida: false,
  descripcion: '26089 Bolsa Horas EB Acceleration',
  tarifa: 47.5,
  facturado: 38760,
  observaciones: null,
  importe: 38760,
  pendiente_facturar: 0,
  consumos: [
    { id: 2, persona: SERGIO, mes: '2026-08', horas: 168 },
    { id: 1, persona: SERGIO, mes: '2026-07', horas: 160 },
  ],
}

const RESUMEN: CpoResumen = (({ consumos: _consumos, ...resto }) => resto)(CPO)

const PENDIENTES: ConsumoPendiente[] = [{ id: 9, persona: SERGIO, mes: '2026-09', horas: 72 }]

let contenedor: VueWrapper | undefined

async function montar(cpos: CpoResumen[] = [RESUMEN], pendientes = PENDIENTES) {
  contenedor = mount(SeccionVisionEconomicaServicio, {
    props: { cpos, pendientes },
    global: { stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  return contenedor
}

function filas(vista: VueWrapper, tabla: string): string[][] {
  return vista
    .get(`table[aria-label="${tabla}"]`)
    .findAll('tbody tr')
    .map((fila) => fila.findAll('td, th').map((celda) => celda.text()))
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(obtenerCpo).mockResolvedValue(CPO)
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
})

describe('SeccionVisionEconomicaServicio', () => {
  it('lista las CPOs del servicio con importe, facturado, pendiente y totales', async () => {
    const vista = await montar()

    expect(vista.get('h3').text()).toBe('Visión económica')
    expect(filas(vista, 'CPOs del servicio: importes')).toEqual([
      [
        'CPO00580512',
        '26089 Bolsa Horas EB Acceleration (816 horas)',
        '38.760,00 €',
        '38.760,00 €',
        '0,00 €',
      ],
      ['Total', '', '38.760,00 €', '38.760,00 €', '0,00 €'],
    ])
    expect(vista.getComponent(RouterLinkStub).props('to')).toBe('/cpos/2')
  })

  it('detalla cada mes lo incurrido y facturado por CPO, y las horas sin CPO', async () => {
    const vista = await montar()

    expect(obtenerCpo).toHaveBeenCalledWith(2)
    expect(filas(vista, 'Detalle mensual')).toEqual([
      [
        'Julio de 2026',
        'CPO00580512',
        '816',
        '160',
        '656',
        '7600,00 €',
        '7600,00 €',
        '31.160,00 €',
      ],
      [
        'Agosto de 2026',
        'CPO00580512',
        '816',
        '168',
        '488',
        '7980,00 €',
        '15.580,00 €',
        '23.180,00 €',
      ],
      ['Septiembre de 2026', 'Pdte CPO', '—', '72', '—', '—', '—', '—'],
      ['Total', '', '', '400', '', '15.580,00 €', '', ''],
    ])
  })

  it('vuelve a cargar el detalle cuando cambian las CPOs', async () => {
    const vista = await montar()
    expect(obtenerCpo).toHaveBeenCalledTimes(1)

    await vista.setProps({ cpos: [{ ...RESUMEN, horas_consumidas: 400 }] })
    await flushPromises()

    expect(obtenerCpo).toHaveBeenCalledTimes(2)
  })

  it('sin CPOs ni horas sin CPO avisa de que no hay datos', async () => {
    const vista = await montar([], [])

    expect(obtenerCpo).not.toHaveBeenCalled()
    expect(vista.text()).toContain('Todavía no hay CPOs ni horas en este servicio.')
  })

  it('muestra el error si no se puede cargar una CPO', async () => {
    vi.mocked(obtenerCpo).mockRejectedValue(new Error('Sin conexión'))
    const vista = await montar()

    expect(vista.get('[role="alert"]').text()).toBe('Sin conexión')
  })
})
