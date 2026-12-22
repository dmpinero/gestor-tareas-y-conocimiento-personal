import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import {
  actualizarConsumo,
  actualizarCpo,
  crearConsumo,
  eliminarConsumo,
  eliminarCpo,
  obtenerCpo,
} from '@/api/cpos'
import { listarPersonasServicio } from '@/api/personas'
import type { CpoDetalle } from '@/api/tipos'
import VistaCpo from '../VistaCpo.vue'

vi.mock('@/api/cpos', () => ({
  obtenerCpo: vi.fn<(id: number) => Promise<unknown>>(),
  actualizarCpo: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
  eliminarCpo: vi.fn<(id: number) => Promise<unknown>>(),
  crearConsumo: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
  actualizarConsumo: vi.fn<(id: number, consumo: number, horas: number) => Promise<unknown>>(),
  eliminarConsumo: vi.fn<(id: number, consumo: number) => Promise<unknown>>(),
}))
vi.mock('@/api/personas', () => ({
  listarPersonasServicio: vi.fn<(id: number) => Promise<unknown>>(),
}))

const ANA = { id: 1, nombre: 'Ana Pérez Gil' }
const LUIS = { id: 2, nombre: 'Luis Gómez Ruiz' }
// Tarifa 50 €/h: importe 1000 €. 2025-12 (8 h) deja el saldo de 2026 en 600 €.
const CPO: CpoDetalle = {
  id: 7,
  codigo: 'CPO-A',
  horas: 20,
  servicio: { id: 5, cliente: 'Acme', nombre: 'Hosting' },
  personas: [ANA, LUIS],
  horas_consumidas: 23.5,
  horas_restantes: -3.5,
  excedida: true,
  descripcion: 'Soporte remoto',
  tarifa: 50,
  facturado: 400,
  observaciones: 'Pedido 123',
  importe: 1000,
  pendiente_facturar: 600,
  consumos: [
    { id: 11, persona: ANA, mes: '2026-11', horas: 5.5 },
    { id: 12, persona: LUIS, mes: '2026-11', horas: 2 },
    { id: 13, persona: ANA, mes: '2026-10', horas: 8 },
    { id: 14, persona: LUIS, mes: '2025-12', horas: 8 },
  ],
}
const SIN_TARIFA: CpoDetalle = {
  ...CPO,
  tarifa: null,
  importe: null,
  pendiente_facturar: null,
}
const CELDA_ANA_NOV = 'input[aria-label="Horas de Ana Pérez Gil en Noviembre de 2026"]'
const CELDA_LUIS_DIC = 'input[aria-label="Horas de Luis Gómez Ruiz en Diciembre de 2026"]'

let contenedor: VueWrapper | undefined
let enrutador: Router

async function montar(id = '7'): Promise<VueWrapper> {
  enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/cpos/:id', component: VistaCpo, props: true },
      { path: '/servicios/:id', component: { template: '<div />' } },
      { path: '/personas/:id', component: { template: '<div />' } },
    ],
  })
  await enrutador.push(`/cpos/${id}`)
  contenedor = mount(VistaCpo, {
    props: { id },
    global: { plugins: [enrutador] },
    attachTo: document.body,
  })
  await flushPromises()
  return contenedor
}

function dialogo(): HTMLElement {
  const elemento = document.body.querySelector<HTMLElement>('[role="alertdialog"]')
  if (!elemento) throw new Error('No se abrió la confirmación')
  return elemento
}

function botonDialogo(texto: string): HTMLButtonElement {
  const boton = [...dialogo().querySelectorAll('button')].find(
    (b) => b.textContent?.trim() === texto,
  )
  if (!boton) throw new Error(`No se encontró el botón "${texto}"`)
  return boton
}

function boton(vista: VueWrapper, texto: string) {
  const encontrado = vista.findAll('button').find((b) => b.text() === texto)
  if (!encontrado) throw new Error(`No se encontró el botón "${texto}"`)
  return encontrado
}

function fila(vista: VueWrapper, mes: string) {
  const encontrada = vista.find(`tr[data-mes-matriz="${mes}"]`)
  if (!encontrada.exists()) throw new Error(`No está la fila ${mes}`)
  return encontrada
}

/** Textos de la fila de la matriz; las celdas editables dan su valor. */
function textos(vista: VueWrapper, mes: string): string[] {
  return fila(vista, mes)
    .findAll('th, td')
    .map((c) => {
      const entrada = c.find('input')
      return entrada.exists() ? (entrada.element as HTMLInputElement).value : c.text()
    })
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 11, 2, 10, 0, 0))
  vi.clearAllMocks()
  vi.mocked(obtenerCpo).mockResolvedValue(structuredClone(CPO))
  vi.mocked(listarPersonasServicio).mockResolvedValue([ANA, LUIS])
})

afterEach(() => {
  vi.useRealTimers()
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('VistaCpo', () => {
  it('muestra los datos de la CPO con los económicos y la barra de consumo', async () => {
    const vista = await montar()

    expect(obtenerCpo).toHaveBeenCalledWith(7)
    expect(vista.get('h2').text()).toBe('CPO CPO-A')
    expect(vista.get('a[href="/servicios/5"]').text()).toContain('Acme – Hosting')
    const datos = vista.get('[data-testid="datos-cpo"]').text()
    expect(datos).toContain('Soporte remoto')
    expect(datos).toContain('Pedido 123')
    expect(datos).toContain('50,00 €/h')
    expect(datos).toContain('1000,00 €')
    expect(datos).toContain('400,00 €')
    expect(vista.get('[data-testid="economico"]').text()).toContain(
      'Pendiente de facturar: 600,00 €',
    )
    expect(vista.get('[role="progressbar"]').attributes('aria-valuenow')).toBe('20')
    expect(vista.get('[data-testid="excedida"]').text()).toBe('Excedida')
  })

  it('matriz del año actual: meses en filas, personas en columnas, € y saldos', async () => {
    const vista = await montar()

    expect((vista.get('#anio-cpo').element as HTMLSelectElement).value).toBe('2026')
    expect(vista.findAll('#anio-cpo option').map((o) => o.text())).toEqual(['2027', '2026', '2025'])
    const cabecera = vista.findAll('table[data-testid="matriz-cpo"] thead th').map((c) => c.text())
    expect(cabecera).toEqual([
      'Mes 2026',
      'Total horas',
      '€ del mes',
      'Horas Ana Pérez Gil',
      'Horas Luis Gómez Ruiz',
      'Saldo inicio mes (€)',
      'Saldo fin mes (€)',
    ])
    expect(vista.findAll('tr[data-mes-matriz]')).toHaveLength(12)
    expect(textos(vista, '2026-01')).toEqual(['Enero', '', '', '', '', '600,00 €', '600,00 €'])
    expect(textos(vista, '2026-10')).toEqual([
      'Octubre',
      '8',
      '400,00 €',
      '8',
      '',
      '600,00 €',
      '200,00 €',
    ])
    expect(textos(vista, '2026-11')).toEqual([
      'Noviembre',
      '7,5',
      '375,00 €',
      '5,5',
      '2',
      '200,00 €',
      '-175,00 €',
    ])
    const celdasNov = fila(vista, '2026-11').findAll('td')
    const saldoFin = celdasNov[celdasNov.length - 1]!
    expect(saldoFin.classes()).toContain('text-destructive')
    const totales = vista
      .get('tfoot tr')
      .findAll('th, td')
      .map((c) => c.text())
    expect(totales).toEqual(['Total 2026', '15,5', '775,00 €', '13,5', '2', '', ''])
  })

  it('sin tarifa no hay columna de € y los saldos van en horas', async () => {
    vi.mocked(obtenerCpo).mockResolvedValue(structuredClone(SIN_TARIFA))
    const vista = await montar()

    const cabecera = vista.findAll('table[data-testid="matriz-cpo"] thead th').map((c) => c.text())
    expect(cabecera).not.toContain('€ del mes')
    expect(cabecera).toContain('Saldo inicio mes (h)')
    expect(textos(vista, '2026-11')).toEqual(['Noviembre', '7,5', '5,5', '2', '4', '-3,5'])
  })

  it('el selector de año cambia la matriz', async () => {
    const vista = await montar()

    await vista.get('#anio-cpo').setValue('2025')

    expect(textos(vista, '2025-12')).toEqual([
      'Diciembre',
      '8',
      '400,00 €',
      '',
      '8',
      '1000,00 €',
      '600,00 €',
    ])
  })

  it('escribir en una celda vacía crea el consumo (Enter) y muestra la CPO devuelta', async () => {
    const vista = await montar()
    const nueva = structuredClone(CPO)
    nueva.consumos.unshift({ id: 15, persona: LUIS, mes: '2026-12', horas: 1.5 })
    vi.mocked(crearConsumo).mockResolvedValue(nueva)

    await vista.get(CELDA_LUIS_DIC).setValue('1,5')
    await vista.get(CELDA_LUIS_DIC).trigger('keydown', { key: 'Enter' })
    await flushPromises()
    await vista.get(CELDA_LUIS_DIC).trigger('blur')
    await flushPromises()

    expect(crearConsumo).toHaveBeenCalledTimes(1)
    expect(crearConsumo).toHaveBeenCalledWith(7, { persona_id: 2, mes: '2026-12', horas: 1.5 })
    expect(textos(vista, '2026-12')[1]).toBe('1,5')
  })

  it('cambiar una celda con consumo lo modifica al salir de ella', async () => {
    const vista = await montar()
    const nueva = structuredClone(CPO)
    nueva.consumos[0]!.horas = 6.25
    vi.mocked(actualizarConsumo).mockResolvedValue(nueva)

    await vista.get(CELDA_ANA_NOV).setValue('6,25')
    await vista.get(CELDA_ANA_NOV).trigger('blur')
    await flushPromises()

    expect(actualizarConsumo).toHaveBeenCalledWith(7, 11, 6.25)
    expect(textos(vista, '2026-11')[1]).toBe('8,25')
  })

  it('vaciar una celda con consumo lo borra', async () => {
    const vista = await montar()
    const nueva = structuredClone(CPO)
    nueva.consumos.shift()
    vi.mocked(eliminarConsumo).mockResolvedValue(nueva)

    await vista.get(CELDA_ANA_NOV).setValue('')
    await vista.get(CELDA_ANA_NOV).trigger('blur')
    await flushPromises()

    expect(eliminarConsumo).toHaveBeenCalledWith(7, 11)
    expect(textos(vista, '2026-11')[1]).toBe('2')
  })

  it('Escape deshace lo escrito sin llamar a la API; sin cambios no se guarda nada', async () => {
    const vista = await montar()

    await vista.get(CELDA_ANA_NOV).setValue('99')
    await vista.get(CELDA_ANA_NOV).trigger('keydown', { key: 'Escape' })
    await vista.get(CELDA_ANA_NOV).trigger('blur')
    await flushPromises()

    expect((vista.get(CELDA_ANA_NOV).element as HTMLInputElement).value).toBe('5,5')
    expect(actualizarConsumo).not.toHaveBeenCalled()
    expect(crearConsumo).not.toHaveBeenCalled()
    expect(eliminarConsumo).not.toHaveBeenCalled()
  })

  it('valida las horas sin llamar a la API y muestra el detalle de la API si falla', async () => {
    const vista = await montar()

    await vista.get(CELDA_LUIS_DIC).setValue('abc')
    await vista.get(CELDA_LUIS_DIC).trigger('blur')
    await flushPromises()
    expect(crearConsumo).not.toHaveBeenCalled()
    expect(vista.get(CELDA_LUIS_DIC).attributes('aria-invalid')).toBe('true')
    expect(vista.get('[data-testid="errores-matriz"]').text()).toContain(
      'Las horas deben ser un número mayor que 0, con 2 decimales como mucho.',
    )

    vi.mocked(crearConsumo).mockRejectedValue(
      new ErrorApi(409, 'Ya hay un consumo de esa persona en ese mes para esta CPO.'),
    )
    await vista.get(CELDA_LUIS_DIC).setValue('3')
    await vista.get(CELDA_LUIS_DIC).trigger('blur')
    await flushPromises()

    expect(vista.get('[data-testid="errores-matriz"]').text()).toContain(
      'Ya hay un consumo de esa persona en ese mes para esta CPO.',
    )
    expect((vista.get(CELDA_LUIS_DIC).element as HTMLInputElement).value).toBe('3')
  })

  it('edita la CPO con sus datos económicos y las personas de su servicio', async () => {
    const vista = await montar()
    vi.mocked(actualizarCpo).mockResolvedValue({
      ...structuredClone(CPO),
      codigo: 'CPO-Z',
      horas: 30,
    })

    await boton(vista, 'Editar').trigger('click')
    await flushPromises()
    expect(listarPersonasServicio).toHaveBeenCalledWith(5)
    await vista.get('#cpo-editar-codigo').setValue('CPO-Z')
    await vista.get('#cpo-editar-horas').setValue('30')
    await vista.get('#cpo-editar-tarifa').setValue('55,5')
    await vista.get('form[aria-label="Editar la CPO CPO-A"]').trigger('submit')
    await flushPromises()

    expect(actualizarCpo).toHaveBeenCalledWith(7, {
      codigo: 'CPO-Z',
      horas: 30,
      personas: [1, 2],
      descripcion: 'Soporte remoto',
      tarifa: 55.5,
      facturado: 400,
      observaciones: 'Pedido 123',
    })
    expect(vista.get('h2').text()).toBe('CPO CPO-Z')
  })

  it('borra la CPO tras confirmarlo y vuelve al servicio', async () => {
    const vista = await montar()
    vi.mocked(eliminarCpo).mockResolvedValue(undefined)

    await boton(vista, 'Borrar').trigger('click')
    await flushPromises()
    expect(dialogo().textContent).toContain('¿Borrar la CPO CPO-A?')
    botonDialogo('Borrar').click()
    await flushPromises()

    expect(eliminarCpo).toHaveBeenCalledWith(7)
    expect(enrutador.currentRoute.value.path).toBe('/servicios/5')
  })

  it('una CPO inexistente muestra «CPO no encontrada»', async () => {
    vi.mocked(obtenerCpo).mockRejectedValue(new ErrorApi(404, 'CPO no encontrada'))
    const vista = await montar('99')

    expect(vista.get('h2').text()).toBe('CPO no encontrada')
  })
})
