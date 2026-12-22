import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ErrorApi } from '@/api/cliente'
import {
  actualizarConsumoPendiente,
  asignarConsumoPendiente,
  crearConsumoPendiente,
  eliminarConsumoPendiente,
  listarConsumosPendientes,
} from '@/api/cpos'
import type { ConsumoPendiente, CpoDetalle, CpoResumen } from '@/api/tipos'
import SeccionPendientesServicio from '../SeccionPendientesServicio.vue'

vi.mock('@/api/cpos', () => ({
  listarConsumosPendientes: vi.fn<(id: number) => Promise<unknown>>(),
  crearConsumoPendiente: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
  actualizarConsumoPendiente: vi.fn<(id: number, p: number, h: number) => Promise<unknown>>(),
  eliminarConsumoPendiente: vi.fn<(id: number, p: number) => Promise<unknown>>(),
  asignarConsumoPendiente: vi.fn<(id: number, p: number, c: number) => Promise<unknown>>(),
}))

const ANA = { id: 1, nombre: 'Ana Pérez Gil' }
const LUIS = { id: 2, nombre: 'Luis Gómez Ruiz' }
const SERVICIO = { id: 5, cliente: 'Acme', nombre: 'Hosting' }
const ECONOMICO = {
  descripcion: null,
  tarifa: null,
  facturado: 0,
  observaciones: null,
  importe: null,
  pendiente_facturar: null,
}
const CPO_ANA: CpoResumen = {
  id: 7,
  codigo: 'CPO-A',
  horas: 10,
  servicio: SERVICIO,
  personas: [ANA, LUIS],
  horas_consumidas: 0,
  horas_restantes: 10,
  excedida: false,
  ...ECONOMICO,
}
const CPO_LUIS: CpoResumen = { ...CPO_ANA, id: 8, codigo: 'CPO-L', personas: [LUIS] }
const PENDIENTES: ConsumoPendiente[] = [
  { id: 21, persona: ANA, mes: '2026-11', horas: 3.5 },
  { id: 22, persona: LUIS, mes: '2026-10', horas: 2 },
]

let contenedor: VueWrapper | undefined

async function montar(): Promise<VueWrapper> {
  contenedor = mount(SeccionPendientesServicio, {
    props: { servicioId: 5, personas: [ANA, LUIS], cpos: [CPO_ANA, CPO_LUIS] },
    attachTo: document.body,
  })
  await flushPromises()
  return contenedor
}

function filas(vista: VueWrapper): string[][] {
  return vista.findAll('tr[data-pendiente]').map((f) =>
    f
      .findAll('td')
      .slice(0, 3)
      .map((c) => c.text()),
  )
}

function boton(vista: VueWrapper, texto: string) {
  const encontrado = vista.findAll('button').find((b) => b.text() === texto)
  if (!encontrado) throw new Error(`No se encontró el botón "${texto}"`)
  return encontrado
}

async function ordenar(vista: VueWrapper, titulo: string): Promise<void> {
  const boton = vista.findAll('thead th button').find((b) => b.text() === titulo)
  if (!boton) throw new Error(`No se encontró la columna "${titulo}"`)
  await boton.trigger('click')
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(listarConsumosPendientes).mockResolvedValue(structuredClone(PENDIENTES))
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('SeccionPendientesServicio', () => {
  it('lista las horas pendientes de CPO del servicio', async () => {
    const vista = await montar()

    expect(listarConsumosPendientes).toHaveBeenCalledWith(5)
    expect(vista.get('h3').text()).toBe('Horas pendientes de CPO')
    expect(filas(vista)).toEqual([
      ['Noviembre de 2026', 'Ana Pérez Gil', '3,5'],
      ['Octubre de 2026', 'Luis Gómez Ruiz', '2'],
    ])
  })

  it('la tabla común busca por persona o mes y ordena por cada columna', async () => {
    const vista = await montar()
    const tabla = vista.get('table[aria-label="Horas pendientes de CPO"]')
    expect(tabla.get('thead th').attributes('aria-sort')).toBe('descending')
    expect(vista.get('[data-contador]').text()).toBe('2 pendientes')

    await vista.get('input[type="search"]').setValue('gomez')
    expect(filas(vista)).toEqual([['Octubre de 2026', 'Luis Gómez Ruiz', '2']])
    expect(vista.get('[data-contador]').text()).toBe('1 de 2 pendientes')
    await vista.get('input[type="search"]').setValue('noviembre')
    expect(filas(vista).map((f) => f[1])).toEqual(['Ana Pérez Gil'])

    await vista.get('input[type="search"]').setValue('')
    await ordenar(vista, 'Mes')
    expect(filas(vista).map((f) => f[0])).toEqual(['Octubre de 2026', 'Noviembre de 2026'])
    await ordenar(vista, 'Horas')
    expect(filas(vista).map((f) => f[2])).toEqual(['2', '3,5'])
    await ordenar(vista, 'Persona')
    await ordenar(vista, 'Persona')
    expect(filas(vista).map((f) => f[1])).toEqual(['Luis Gómez Ruiz', 'Ana Pérez Gil'])
  })

  it('sin horas pendientes lo indica y mantiene el formulario de alta', async () => {
    vi.mocked(listarConsumosPendientes).mockResolvedValue([])
    const vista = await montar()

    expect(vista.text()).toContain('No hay horas pendientes de CPO.')
    expect(vista.find('form[aria-label="Añadir horas pendientes"]').exists()).toBe(true)
  })

  it('añade horas pendientes con una persona del servicio', async () => {
    const vista = await montar()
    vi.mocked(crearConsumoPendiente).mockResolvedValue({
      id: 23,
      persona: LUIS,
      mes: '2026-12',
      horas: 1.25,
    })
    const formulario = vista.get('form[aria-label="Añadir horas pendientes"]')

    await formulario.trigger('submit')
    expect(crearConsumoPendiente).not.toHaveBeenCalled()
    expect(formulario.findAll('[role="alert"]')).toHaveLength(3)

    await vista.get('#persona-pendiente-nuevo').setValue('2')
    await vista.get('#mes-pendiente-nuevo').setValue('2026-12')
    await vista.get('#horas-pendiente-nuevo').setValue('1,25')
    await formulario.trigger('submit')
    await flushPromises()

    expect(crearConsumoPendiente).toHaveBeenCalledWith(5, {
      persona_id: 2,
      mes: '2026-12',
      horas: 1.25,
    })
    expect(filas(vista)[0]).toEqual(['Diciembre de 2026', 'Luis Gómez Ruiz', '1,25'])
  })

  it('muestra el 409 de la API al añadir', async () => {
    const vista = await montar()
    vi.mocked(crearConsumoPendiente).mockRejectedValue(
      new ErrorApi(409, 'Ya hay horas pendientes de CPO de esa persona en ese mes.'),
    )

    await vista.get('#persona-pendiente-nuevo').setValue('1')
    await vista.get('#mes-pendiente-nuevo').setValue('2026-11')
    await vista.get('#horas-pendiente-nuevo').setValue('1')
    await vista.get('form[aria-label="Añadir horas pendientes"]').trigger('submit')
    await flushPromises()

    expect(vista.get('form[aria-label="Añadir horas pendientes"] [role="alert"]').text()).toBe(
      'Ya hay horas pendientes de CPO de esa persona en ese mes.',
    )
  })

  it('edita las horas de un pendiente', async () => {
    const vista = await montar()
    vi.mocked(actualizarConsumoPendiente).mockResolvedValue({ ...PENDIENTES[0]!, horas: 4 })

    await vista
      .get('button[aria-label="Editar horas pendientes de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('click')
    await vista
      .get('input[aria-label="Horas pendientes de Ana Pérez Gil en Noviembre de 2026"]')
      .setValue('4')
    await vista
      .get('form[aria-label="Editar horas pendientes de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('submit')
    await flushPromises()

    expect(actualizarConsumoPendiente).toHaveBeenCalledWith(5, 21, 4)
    expect(filas(vista)[0]).toEqual(['Noviembre de 2026', 'Ana Pérez Gil', '4'])
  })

  it('borra un pendiente tras confirmarlo', async () => {
    const vista = await montar()
    vi.mocked(eliminarConsumoPendiente).mockResolvedValue(undefined)

    await vista
      .get('button[aria-label="Borrar horas pendientes de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('click')
    await flushPromises()
    const dialogo = document.body.querySelector<HTMLElement>('[role="alertdialog"]')!
    const confirmar = [...dialogo.querySelectorAll('button')].find(
      (b) => b.textContent?.trim() === 'Borrar',
    )!
    confirmar.click()
    await flushPromises()

    expect(eliminarConsumoPendiente).toHaveBeenCalledWith(5, 21)
    expect(filas(vista)).toHaveLength(1)
  })

  it('emite la lista de pendientes al cargarla y cada vez que cambia', async () => {
    const vista = await montar()
    const emitidas = () => vista.emitted<[{ id: number }[]]>('cambio') ?? []
    const ultimaLista = () => {
      const lista = emitidas()
      return lista[lista.length - 1]?.[0].map((p) => p.id)
    }
    expect(ultimaLista()).toEqual([21, 22])

    vi.mocked(eliminarConsumoPendiente).mockResolvedValue(undefined)
    await vista
      .get('button[aria-label="Borrar horas pendientes de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('click')
    await flushPromises()
    const dialogo = document.body.querySelector<HTMLElement>('[role="alertdialog"]')!
    ;[...dialogo.querySelectorAll('button')]
      .find((b) => b.textContent?.trim() === 'Borrar')!
      .click()
    await flushPromises()

    expect(ultimaLista()).toEqual([22])
  })

  it('asigna a una CPO del servicio que tiene a esa persona y emite la CPO', async () => {
    const vista = await montar()
    const cpo: CpoDetalle = {
      ...CPO_ANA,
      horas_consumidas: 3.5,
      horas_restantes: 6.5,
      consumos: [{ id: 40, persona: ANA, mes: '2026-11', horas: 3.5 }],
    }
    vi.mocked(asignarConsumoPendiente).mockResolvedValue(cpo)

    await vista
      .get('button[aria-label="Asignar a CPO las horas de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('click')
    const formulario = vista.get(
      'form[aria-label="Asignar a CPO las horas de Ana Pérez Gil en Noviembre de 2026"]',
    )
    // Solo CPO-A tiene a Ana.
    expect(formulario.findAll('option:not([disabled])').map((o) => o.text())).toEqual(['CPO-A'])
    await formulario.get('select').setValue('7')
    await formulario.trigger('submit')
    await flushPromises()

    expect(asignarConsumoPendiente).toHaveBeenCalledWith(5, 21, 7)
    expect(vista.emitted('asignado')?.[0]).toEqual([cpo])
    expect(filas(vista)).toEqual([['Octubre de 2026', 'Luis Gómez Ruiz', '2']])
  })

  it('muestra el 409 al asignar y conserva el pendiente', async () => {
    const vista = await montar()
    vi.mocked(asignarConsumoPendiente).mockRejectedValue(
      new ErrorApi(409, 'Ya hay un consumo de esa persona en ese mes para esta CPO.'),
    )

    await boton(vista, 'Asignar a CPO').trigger('click')
    const formulario = vista.get('form[aria-label^="Asignar a CPO"]')
    await formulario.get('select').setValue('7')
    await formulario.trigger('submit')
    await flushPromises()

    expect(formulario.get('[role="alert"]').text()).toBe(
      'Ya hay un consumo de esa persona en ese mes para esta CPO.',
    )
    expect(filas(vista)).toHaveLength(2)
  })

  it('sin CPOs con esa persona lo avisa', async () => {
    contenedor = mount(SeccionPendientesServicio, {
      props: { servicioId: 5, personas: [ANA, LUIS], cpos: [CPO_LUIS] },
    })
    await flushPromises()

    await contenedor
      .get('button[aria-label="Asignar a CPO las horas de Ana Pérez Gil en Noviembre de 2026"]')
      .trigger('click')

    expect(contenedor.text()).toContain('Ninguna CPO del servicio tiene a esta persona.')
  })
})
