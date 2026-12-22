import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import {
  asignarConsumoPendiente,
  listarConsumosPendientes,
  listarCposServicio,
  obtenerCpo,
} from '@/api/cpos'
import { listarPersonasServicio } from '@/api/personas'
import { actualizarServicio, eliminarServicio, obtenerServicio } from '@/api/servicios'
import type { CpoDetalle, CpoResumen, Servicio } from '@/api/tipos'
import VistaServicio from '../VistaServicio.vue'

vi.mock('@/api/servicios', () => ({
  obtenerServicio: vi.fn<(id: number) => Promise<unknown>>(),
  actualizarServicio: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
  eliminarServicio: vi.fn<(id: number) => Promise<unknown>>(),
}))

vi.mock('@/api/personas', () => ({
  listarPersonas: vi.fn<() => Promise<unknown>>().mockResolvedValue([]),
  listarPersonasServicio: vi.fn<(id: number) => Promise<unknown>>(),
  asignarPersonasServicio: vi.fn<(id: number, ids: number[]) => Promise<unknown>>(),
}))

vi.mock('@/api/cpos', () => ({
  listarCposServicio: vi.fn<(id: number) => Promise<unknown>>(),
  obtenerCpo: vi.fn<(id: number) => Promise<unknown>>(),
  crearCpo: vi.fn<(datos: unknown) => Promise<unknown>>(),
  actualizarCpo: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
  listarConsumosPendientes: vi.fn<(id: number) => Promise<unknown>>(),
  crearConsumoPendiente: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
  actualizarConsumoPendiente: vi.fn<(id: number, p: number, h: number) => Promise<unknown>>(),
  eliminarConsumoPendiente: vi.fn<(id: number, p: number) => Promise<unknown>>(),
  asignarConsumoPendiente: vi.fn<(id: number, p: number, c: number) => Promise<unknown>>(),
}))

const SERVICIO: Servicio = { id: 5, cliente: 'Acme', nombre: 'Hosting' }
const FORM_EDICION = 'form[aria-label="Editar servicio"]'

let contenedor: VueWrapper | undefined
let enrutador: Router

async function montar(id = '5'): Promise<VueWrapper> {
  enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/servicios', component: { template: '<div />' } },
      { path: '/servicios/:id', component: VistaServicio, props: true },
    ],
  })
  await enrutador.push(`/servicios/${id}`)
  contenedor = mount(VistaServicio, {
    props: { id },
    global: { plugins: [createPinia(), enrutador] },
    attachTo: document.body,
  })
  await flushPromises()
  return contenedor
}

function datos(vista: VueWrapper): string[] {
  return vista.findAll('dl > div').map((fila) => fila.text())
}

function boton(vista: VueWrapper, texto: string) {
  const encontrado = vista.findAll('button').find((b) => b.text() === texto)
  if (!encontrado) throw new Error(`No se encontró el botón "${texto}"`)
  return encontrado
}

function botonDialogo(texto: string): HTMLButtonElement {
  const dialogo = document.body.querySelector<HTMLElement>('[role="alertdialog"]')
  if (!dialogo) throw new Error('No se abrió la confirmación')
  const encontrado = [...dialogo.querySelectorAll('button')].find(
    (b) => b.textContent?.trim() === texto,
  )
  if (!encontrado) throw new Error(`No se encontró el botón "${texto}"`)
  return encontrado
}

async function editar(vista: VueWrapper, cliente: string, nombre: string): Promise<void> {
  await boton(vista, 'Editar').trigger('click')
  await vista.get('#cliente-servicio').setValue(cliente)
  await vista.get('#nombre-servicio').setValue(nombre)
  await vista.get(FORM_EDICION).trigger('submit')
  await flushPromises()
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(obtenerServicio).mockResolvedValue(structuredClone(SERVICIO))
  vi.mocked(listarPersonasServicio).mockResolvedValue([{ id: 1, nombre: 'Ana Pérez Gil' }])
  // «Visión económica» pide el detalle de cada CPO: la de la lista, sin consumos.
  vi.mocked(obtenerCpo).mockImplementation(async (id) => {
    const cpos = (await vi.mocked(listarCposServicio).mock.results[0]?.value) as
      CpoResumen[] | undefined
    const cpo = cpos?.find((c) => c.id === id)
    if (!cpo) throw new Error(`CPO ${id} no encontrada`)
    return { ...cpo, consumos: [] }
  })
  vi.mocked(listarCposServicio).mockResolvedValue([])
  vi.mocked(listarConsumosPendientes).mockResolvedValue([])
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('VistaServicio', () => {
  it('muestra el cliente y el nombre del servicio', async () => {
    const vista = await montar()

    expect(obtenerServicio).toHaveBeenCalledWith(5)
    expect(vista.get('h2').text()).toBe('Acme – Hosting')
    expect(datos(vista)).toEqual(['ClienteAcme', 'Nombre del servicioHosting'])
    expect(vista.get('a[href="/servicios"]').text()).toContain('Volver a Servicios')
  })

  it('muestra las secciones «Personas», «CPOs», «Horas pendientes de CPO» y «Visión económica»; la de CPOs ofrece las personas del servicio', async () => {
    const vista = await montar()

    expect(listarPersonasServicio).toHaveBeenCalledWith(5)
    expect(listarCposServicio).toHaveBeenCalledWith(5)
    expect(listarConsumosPendientes).toHaveBeenCalledWith(5)
    expect(vista.findAll('h3').map((h) => h.text())).toEqual([
      'Datos del servicio',
      'Personas',
      'CPOs',
      'Horas pendientes de CPO',
      'Visión económica',
    ])
    expect(vista.get('ul[aria-label="Personas del servicio"]').text()).toContain('Ana Pérez Gil')
    expect(vista.text()).toContain('Este servicio todavía no tiene CPOs.')

    await boton(vista, 'Nueva CPO').trigger('click')
    expect(vista.get('form[aria-label="Crear CPO"]').text()).toContain('Ana Pérez Gil')
  })

  it('al asignar horas pendientes a una CPO, la sección «CPOs» la muestra recalculada', async () => {
    const ana = { id: 1, nombre: 'Ana Pérez Gil' }
    const cpo: CpoResumen = {
      id: 7,
      codigo: 'CPO-A',
      horas: 10,
      servicio: SERVICIO,
      personas: [ana],
      horas_consumidas: 0,
      horas_restantes: 10,
      excedida: false,
      descripcion: null,
      tarifa: null,
      facturado: 0,
      observaciones: null,
      importe: null,
      pendiente_facturar: null,
    }
    vi.mocked(listarCposServicio).mockResolvedValue([cpo])
    vi.mocked(listarConsumosPendientes).mockResolvedValue([
      { id: 21, persona: ana, mes: '2026-11', horas: 4 },
    ])
    const recalculada: CpoDetalle = {
      ...cpo,
      horas_consumidas: 4,
      horas_restantes: 6,
      consumos: [{ id: 40, persona: ana, mes: '2026-11', horas: 4 }],
    }
    vi.mocked(asignarConsumoPendiente).mockResolvedValue(recalculada)
    const vista = await montar()

    await boton(vista, 'Asignar a CPO').trigger('click')
    await vista.get('form[aria-label^="Asignar a CPO"]').trigger('submit')
    await flushPromises()

    expect(asignarConsumoPendiente).toHaveBeenCalledWith(5, 21, 7)
    expect(vista.get('li[data-cpo] [data-testid="resumen-consumo"]').text()).toContain(
      'Restantes: 6 h',
    )
    expect(vista.text()).toContain('No hay horas pendientes de CPO.')
  })

  it('un id inexistente muestra «Servicio no encontrado»', async () => {
    vi.mocked(obtenerServicio).mockRejectedValue(new ErrorApi(404, 'No existe'))
    const vista = await montar('99')

    expect(vista.text()).toContain('Servicio no encontrado')
    expect(vista.find('dl').exists()).toBe(false)
  })

  it('un id no numérico muestra «Servicio no encontrado» sin llamar a la API', async () => {
    const vista = await montar('abc')

    expect(obtenerServicio).not.toHaveBeenCalled()
    expect(vista.text()).toContain('Servicio no encontrado')
  })

  it('si la API falla muestra el error', async () => {
    vi.mocked(obtenerServicio).mockRejectedValue(new ErrorApi(500, 'Caída'))
    const vista = await montar()

    expect(vista.get('[role="alert"]').text()).toBe('Caída')
    expect(vista.text()).not.toContain('Servicio no encontrado')
  })

  it('«Editar» abre el formulario con los datos actuales', async () => {
    const vista = await montar()

    await boton(vista, 'Editar').trigger('click')

    expect((vista.get('#cliente-servicio').element as HTMLInputElement).value).toBe('Acme')
    expect((vista.get('#nombre-servicio').element as HTMLInputElement).value).toBe('Hosting')
  })

  it('guarda los datos recortados y vuelve a mostrarlos', async () => {
    const vista = await montar()
    vi.mocked(actualizarServicio).mockResolvedValue({ id: 5, cliente: 'Beta', nombre: 'Web' })

    await editar(vista, ' Beta ', ' Web ')

    expect(actualizarServicio).toHaveBeenCalledWith(5, { cliente: 'Beta', nombre: 'Web' })
    expect(vista.find(FORM_EDICION).exists()).toBe(false)
    expect(datos(vista)).toEqual(['ClienteBeta', 'Nombre del servicioWeb'])
    expect(vista.get('h2').text()).toBe('Beta – Web')
  })

  it('al editar muestra los errores de validación sin llamar a la API', async () => {
    const vista = await montar()

    await editar(vista, 'x'.repeat(201), '  ')

    expect(actualizarServicio).not.toHaveBeenCalled()
    expect(vista.findAll('[role="alert"]').map((a) => a.text())).toEqual([
      'El cliente no puede superar los 200 caracteres.',
      'El nombre del servicio es obligatorio.',
    ])
  })

  it('al editar muestra el detalle de la API si ya existe (409) y sigue editando', async () => {
    const vista = await montar()
    vi.mocked(actualizarServicio).mockRejectedValue(
      new ErrorApi(409, 'Ya existe un servicio con ese cliente y nombre.'),
    )

    await editar(vista, 'Zeta', 'Soporte')

    expect(vista.get('[role="alert"]').text()).toBe(
      'Ya existe un servicio con ese cliente y nombre.',
    )
    expect(vista.find(FORM_EDICION).exists()).toBe(true)
  })

  it('«Cancelar» cierra el formulario sin guardar', async () => {
    const vista = await montar()

    await boton(vista, 'Editar').trigger('click')
    await vista.get('#cliente-servicio').setValue('Otro')
    await boton(vista, 'Cancelar').trigger('click')

    expect(vista.find(FORM_EDICION).exists()).toBe(false)
    expect(datos(vista)).toEqual(['ClienteAcme', 'Nombre del servicioHosting'])
  })

  it('«Borrar» pide confirmación; al confirmar lo elimina y vuelve a /servicios', async () => {
    const vista = await montar()
    vi.mocked(eliminarServicio).mockResolvedValue(undefined)

    await boton(vista, 'Borrar').trigger('click')
    await flushPromises()
    expect(document.body.querySelector('[role="alertdialog"]')?.textContent).toContain(
      '¿Borrar el servicio Acme – Hosting?',
    )
    expect(eliminarServicio).not.toHaveBeenCalled()

    botonDialogo('Borrar').click()
    await flushPromises()

    expect(eliminarServicio).toHaveBeenCalledWith(5)
    expect(enrutador.currentRoute.value.path).toBe('/servicios')
  })

  it('cancelar la confirmación no borra nada', async () => {
    const vista = await montar()

    await boton(vista, 'Borrar').trigger('click')
    await flushPromises()
    botonDialogo('Cancelar').click()
    await flushPromises()

    expect(eliminarServicio).not.toHaveBeenCalled()
    expect(enrutador.currentRoute.value.path).toBe('/servicios/5')
  })

  it('si borrar falla muestra el error en la confirmación y no navega', async () => {
    const vista = await montar()
    vi.mocked(eliminarServicio).mockRejectedValue(new ErrorApi(500, 'Caída'))

    await boton(vista, 'Borrar').trigger('click')
    await flushPromises()
    botonDialogo('Borrar').click()
    await flushPromises()

    expect(document.body.querySelector('[role="alertdialog"]')?.textContent).toContain('Caída')
    expect(enrutador.currentRoute.value.path).toBe('/servicios/5')
  })
})
