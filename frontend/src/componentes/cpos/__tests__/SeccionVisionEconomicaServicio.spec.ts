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

const CPO_SIN_TARIFA: CpoDetalle = {
  ...CPO,
  id: 3,
  codigo: 'CPO99',
  horas: 10,
  horas_consumidas: 0,
  horas_restantes: 10,
  descripcion: null,
  tarifa: null,
  facturado: 100,
  importe: null,
  pendiente_facturar: null,
  consumos: [],
}
const RESUMEN_SIN_TARIFA: CpoResumen = (({ consumos: _consumos, ...resto }) => resto)(
  CPO_SIN_TARIFA,
)

function celdas(fila: { findAll: (s: string) => { text: () => string }[] }): string[] {
  return fila.findAll('td, th').map((celda) => celda.text())
}

function filas(vista: VueWrapper, tabla: string): string[][] {
  return vista.get(`table[aria-label="${tabla}"]`).findAll('tbody tr').map(celdas)
}

function total(vista: VueWrapper, tabla: string): string[] {
  return celdas(vista.get(`table[aria-label="${tabla}"] tfoot tr`))
}

/** La tabla común con ese `data-testid` (buscador, contador y tabla). */
function bloque(vista: VueWrapper, id: string) {
  return vista.get(`[data-testid="${id}"]`)
}

async function ordenar(vista: VueWrapper, id: string, titulo: string): Promise<void> {
  const boton = bloque(vista, id)
    .findAll('thead th button')
    .find((b) => b.text() === titulo)
  if (!boton) throw new Error(`No se encontró la columna "${titulo}"`)
  await boton.trigger('click')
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
    ])
    expect(total(vista, 'CPOs del servicio: importes')).toEqual([
      'Total',
      '',
      '38.760,00 €',
      '38.760,00 €',
      '0,00 €',
    ])
    expect(vista.findAll('tr[data-fila-cpo]')).toHaveLength(1)
    expect(bloque(vista, 'vision-cpos').get('[data-contador]').text()).toBe('1 CPO')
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
    ])
    expect(total(vista, 'Detalle mensual')).toEqual([
      'Total',
      '',
      '',
      '400',
      '',
      '15.580,00 €',
      '',
      '',
    ])
    expect(vista.findAll('tr[data-fila-mes]')).toHaveLength(3)
    expect(bloque(vista, 'vision-meses').get('[data-contador]').text()).toBe('3 líneas')
    expect(vista.get('[data-testid="horas-sin-cpo"]').text()).toBe(
      '72 horas sin CPO pendientes de facturar.',
    )
  })

  it('busca y ordena las CPOs, con los totales de las visibles', async () => {
    vi.mocked(obtenerCpo).mockImplementation(async (id) => (id === 2 ? CPO : CPO_SIN_TARIFA))
    const vista = await montar([RESUMEN, RESUMEN_SIN_TARIFA])
    const codigos = () => filas(vista, 'CPOs del servicio: importes').map((f) => f[0])

    expect(codigos()).toEqual(['CPO00580512', 'CPO99'])
    expect(total(vista, 'CPOs del servicio: importes')[3]).toBe('38.860,00 €')

    await bloque(vista, 'vision-cpos').get('input[type="search"]').setValue('bolsa')
    expect(codigos()).toEqual(['CPO00580512'])
    expect(bloque(vista, 'vision-cpos').get('[data-contador]').text()).toBe('1 de 2 CPOs')
    expect(total(vista, 'CPOs del servicio: importes')[3]).toBe('38.760,00 €')

    await bloque(vista, 'vision-cpos').get('input[type="search"]').setValue('')
    await ordenar(vista, 'vision-cpos', 'Facturado')
    expect(codigos()).toEqual(['CPO99', 'CPO00580512'])
    // Sin importe, al final en los dos sentidos.
    await ordenar(vista, 'vision-cpos', 'Importe')
    expect(codigos()).toEqual(['CPO00580512', 'CPO99'])
    await ordenar(vista, 'vision-cpos', 'Importe')
    expect(codigos()).toEqual(['CPO00580512', 'CPO99'])
    await ordenar(vista, 'vision-cpos', 'CPO')
    await ordenar(vista, 'vision-cpos', 'CPO')
    expect(codigos()).toEqual(['CPO99', 'CPO00580512'])
  })

  it('busca y ordena el detalle mensual, con los totales de las líneas visibles', async () => {
    const vista = await montar()
    const meses = () => filas(vista, 'Detalle mensual').map((f) => f[0])

    await bloque(vista, 'vision-meses').get('input[type="search"]').setValue('pdte')
    expect(meses()).toEqual(['Septiembre de 2026'])
    expect(bloque(vista, 'vision-meses').get('[data-contador]').text()).toBe('1 de 3 líneas')
    expect(total(vista, 'Detalle mensual')).toEqual(['Total', '', '', '72', '', '0,00 €', '', ''])

    await bloque(vista, 'vision-meses').get('input[type="search"]').setValue('agosto')
    expect(total(vista, 'Detalle mensual')[3]).toBe('168')
    expect(total(vista, 'Detalle mensual')[5]).toBe('7980,00 €')

    await bloque(vista, 'vision-meses').get('input[type="search"]').setValue('')
    await ordenar(vista, 'vision-meses', 'Mes')
    expect(meses()).toEqual(['Septiembre de 2026', 'Agosto de 2026', 'Julio de 2026'])
    await ordenar(vista, 'vision-meses', 'H. incurridas')
    expect(meses()).toEqual(['Septiembre de 2026', 'Julio de 2026', 'Agosto de 2026'])
    // Sin facturado (horas sin CPO), al final en los dos sentidos.
    await ordenar(vista, 'vision-meses', 'Facturado mes')
    await ordenar(vista, 'vision-meses', 'Facturado mes')
    expect(meses()).toEqual(['Agosto de 2026', 'Julio de 2026', 'Septiembre de 2026'])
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
