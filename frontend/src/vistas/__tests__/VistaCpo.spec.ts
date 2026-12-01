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
const CPO: CpoDetalle = {
  id: 7,
  codigo: 'CPO-A',
  horas: 20,
  servicio: { id: 5, cliente: 'Acme', nombre: 'Hosting' },
  personas: [ANA, LUIS],
  horas_consumidas: 15.5,
  horas_restantes: 4.5,
  excedida: false,
  consumos: [
    { id: 11, persona: ANA, mes: '2026-11', horas: 5.5 },
    { id: 12, persona: LUIS, mes: '2026-11', horas: 2 },
    { id: 13, persona: ANA, mes: '2026-10', horas: 8 },
  ],
}
const EXCEDIDA: CpoDetalle = {
  ...CPO,
  horas_consumidas: 25.5,
  horas_restantes: -5.5,
  excedida: true,
  consumos: [{ id: 14, persona: LUIS, mes: '2026-12', horas: 10 }, ...CPO.consumos],
}
const FORM_CONSUMO = 'form[aria-label="Añadir consumo"]'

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

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(obtenerCpo).mockResolvedValue(structuredClone(CPO))
  vi.mocked(listarPersonasServicio).mockResolvedValue([ANA, LUIS])
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('VistaCpo', () => {
  it('muestra los datos, la barra de consumo y el histórico por mes y persona', async () => {
    const vista = await montar()

    expect(obtenerCpo).toHaveBeenCalledWith(7)
    expect(vista.get('h2').text()).toBe('CPO CPO-A')
    expect(vista.get('a[href="/servicios/5"]').text()).toContain('Acme – Hosting')
    const barra = vista.get('[role="progressbar"]')
    expect(barra.attributes('aria-valuenow')).toBe('15.5')
    expect(vista.get('[data-testid="resumen-consumo"]').text()).toContain('Restantes: 4,5 h')
    expect(vista.find('[data-testid="excedida"]').exists()).toBe(false)
    const meses = vista.findAll('[data-mes]')
    expect(meses.map((m) => m.get('h3').text())).toEqual(['Noviembre de 2026', 'Octubre de 2026'])
    expect(
      meses[0]!.findAll('tr[data-consumo]').map((f) =>
        f
          .findAll('td')
          .slice(0, 2)
          .map((c) => c.text()),
      ),
    ).toEqual([
      ['Ana Pérez Gil', '5,5'],
      ['Luis Gómez Ruiz', '2'],
    ])
    expect(meses[0]!.get('[data-testid="total-mes"]').text()).toBe('7,5')
  })

  it('una CPO excedida se marca y muestra las restantes en negativo', async () => {
    vi.mocked(obtenerCpo).mockResolvedValue(structuredClone(EXCEDIDA))
    const vista = await montar()

    expect(vista.get('[data-testid="excedida"]').text()).toBe('Excedida')
    expect(vista.get('[data-testid="resumen-consumo"]').text()).toContain('Restantes: -5,5 h')
  })

  it('añade un consumo y muestra la CPO que devuelve la API', async () => {
    const vista = await montar()
    vi.mocked(crearConsumo).mockResolvedValue(structuredClone(EXCEDIDA))

    await vista.get('#persona-consumo-nuevo').setValue('2')
    await vista.get('#mes-consumo-nuevo').setValue('2026-12')
    await vista.get('#horas-consumo-nuevo').setValue('10')
    await vista.get(FORM_CONSUMO).trigger('submit')
    await flushPromises()

    expect(crearConsumo).toHaveBeenCalledWith(7, { persona_id: 2, mes: '2026-12', horas: 10 })
    expect(vista.find('[data-testid="excedida"]').exists()).toBe(true)
    expect(vista.findAll('[data-mes] h3')[0]!.text()).toBe('Diciembre de 2026')
  })

  it('al añadir valida los campos sin llamar a la API', async () => {
    const vista = await montar()

    await vista.get(FORM_CONSUMO).trigger('submit')

    expect(crearConsumo).not.toHaveBeenCalled()
    expect(
      vista
        .get(FORM_CONSUMO)
        .findAll('[role="alert"]')
        .map((a) => a.text()),
    ).toEqual([
      'Elige la persona.',
      'Elige el mes.',
      'Las horas deben ser un número mayor que 0, con 2 decimales como mucho.',
    ])
  })

  it('muestra el detalle de la API si ya hay consumo en ese mes (409)', async () => {
    const vista = await montar()
    vi.mocked(crearConsumo).mockRejectedValue(
      new ErrorApi(409, 'Ya hay un consumo de esa persona en ese mes para esta CPO.'),
    )

    await vista.get('#persona-consumo-nuevo').setValue('1')
    await vista.get('#mes-consumo-nuevo').setValue('2026-11')
    await vista.get('#horas-consumo-nuevo').setValue('1')
    await vista.get(FORM_CONSUMO).trigger('submit')
    await flushPromises()

    expect(vista.get(FORM_CONSUMO).get('[role="alert"]').text()).toBe(
      'Ya hay un consumo de esa persona en ese mes para esta CPO.',
    )
  })

  it('edita las horas de un consumo', async () => {
    const vista = await montar()
    vi.mocked(actualizarConsumo).mockResolvedValue(structuredClone(CPO))

    await vista
      .get('button[aria-label="Editar horas de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('click')
    await vista
      .get('input[aria-label="Horas de Ana Pérez Gil en Noviembre de 2026"]')
      .setValue('6,25')
    await vista
      .get('form[aria-label="Editar horas de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('submit')
    await flushPromises()

    expect(actualizarConsumo).toHaveBeenCalledWith(7, 11, 6.25)
    expect(
      vista.find('input[aria-label="Horas de Ana Pérez Gil en Noviembre de 2026"]').exists(),
    ).toBe(false)
  })

  it('borra un consumo tras confirmarlo', async () => {
    const vista = await montar()
    const sinConsumo = { ...structuredClone(CPO), consumos: CPO.consumos.slice(1) }
    vi.mocked(eliminarConsumo).mockResolvedValue(sinConsumo)

    await vista
      .get('button[aria-label="Borrar consumo de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('click')
    await flushPromises()
    expect(dialogo().textContent).toContain(
      '¿Borrar el consumo de Ana Pérez Gil de Noviembre de 2026?',
    )
    botonDialogo('Borrar').click()
    await flushPromises()

    expect(eliminarConsumo).toHaveBeenCalledWith(7, 11)
    expect(vista.findAll('tr[data-consumo]')).toHaveLength(2)
  })

  it('edita la CPO con las personas de su servicio', async () => {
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
    await vista.get('form[aria-label="Editar la CPO CPO-A"]').trigger('submit')
    await flushPromises()

    expect(actualizarCpo).toHaveBeenCalledWith(7, { codigo: 'CPO-Z', horas: 30, personas: [1, 2] })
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
