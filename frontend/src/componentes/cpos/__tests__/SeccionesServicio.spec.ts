import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { actualizarCpo, crearCpo, listarCposServicio } from '@/api/cpos'
import { asignarPersonasServicio, listarPersonas, listarPersonasServicio } from '@/api/personas'
import type { CpoDetalle, CpoResumen, Persona } from '@/api/tipos'
import SeccionCposServicio from '../SeccionCposServicio.vue'
import SeccionPersonasServicio from '../SeccionPersonasServicio.vue'

vi.mock('@/api/cpos', () => ({
  listarCposServicio: vi.fn<(id: number) => Promise<unknown>>(),
  crearCpo: vi.fn<(datos: unknown) => Promise<unknown>>(),
  actualizarCpo: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
}))
vi.mock('@/api/personas', () => ({
  listarPersonas: vi.fn<() => Promise<unknown>>(),
  listarPersonasServicio: vi.fn<(id: number) => Promise<unknown>>(),
  asignarPersonasServicio: vi.fn<(id: number, ids: number[]) => Promise<unknown>>(),
}))

const ANA = { id: 1, nombre: 'Ana Pérez Gil' }
const LUIS = { id: 2, nombre: 'Luis Gómez Ruiz' }
const BEA = { id: 3, nombre: 'Bea Sanz Mora' }
const SERVICIO = { id: 5, cliente: 'Acme', nombre: 'Hosting' }
const CPO: CpoResumen = {
  id: 7,
  codigo: 'CPO-A',
  horas: 10,
  servicio: SERVICIO,
  personas: [ANA],
  horas_consumidas: 12,
  horas_restantes: -2,
  excedida: true,
  descripcion: 'Soporte',
  tarifa: 50,
  facturado: 600,
  observaciones: null,
  importe: 500,
  pendiente_facturar: -100,
}
const SIN_ECONOMICO = {
  descripcion: null,
  tarifa: null,
  facturado: 0,
  observaciones: null,
}

let contenedor: VueWrapper | undefined

function enrutador() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' } },
      { path: '/personas', component: { template: '<div />' } },
      { path: '/personas/:id', component: { template: '<div />' } },
      { path: '/cpos/:id', component: { template: '<div />' } },
    ],
  })
}

async function montarPersonas(): Promise<VueWrapper> {
  contenedor = mount(SeccionPersonasServicio, {
    props: {
      servicioId: 5,
      personas: [] as Persona[],
      'onUpdate:personas': (lista: Persona[]) => contenedor?.setProps({ personas: lista }),
    },
    global: { plugins: [createPinia(), enrutador()] },
  })
  await flushPromises()
  return contenedor
}

async function montarCpos(personas: Persona[] = [ANA, LUIS]): Promise<VueWrapper> {
  contenedor = mount(SeccionCposServicio, {
    props: { servicioId: 5, personas },
    global: { plugins: [enrutador()] },
  })
  await flushPromises()
  return contenedor
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(listarPersonas).mockResolvedValue([ANA, BEA, LUIS])
  vi.mocked(listarPersonasServicio).mockResolvedValue([ANA])
  vi.mocked(listarCposServicio).mockResolvedValue([structuredClone(CPO)])
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
})

describe('SeccionPersonasServicio', () => {
  it('muestra las personas del servicio y las emite', async () => {
    const vista = await montarPersonas()

    expect(listarPersonasServicio).toHaveBeenCalledWith(5)
    expect(vista.get('h3').text()).toBe('Personas')
    expect(vista.findAll('ul[aria-label="Personas del servicio"] a').map((a) => a.text())).toEqual([
      'Ana Pérez Gil',
    ])
    expect(vista.emitted('update:personas')?.[0]).toEqual([[ANA]])
  })

  it('asocia personas del catálogo', async () => {
    const vista = await montarPersonas()
    vi.mocked(asignarPersonasServicio).mockResolvedValue([ANA, LUIS])

    await vista
      .findAll('button')
      .find((b) => b.text() === 'Elegir personas')!
      .trigger('click')
    await flushPromises()
    expect((vista.get('#persona-servicio-1').element as HTMLInputElement).checked).toBe(true)
    await vista.get('#persona-servicio-2').setValue(true)
    await vista.get('form[aria-label="Elegir personas del servicio"]').trigger('submit')
    await flushPromises()

    expect(asignarPersonasServicio).toHaveBeenCalledWith(5, [1, 2])
    expect(vista.findAll('ul[aria-label="Personas del servicio"] a').map((a) => a.text())).toEqual([
      'Ana Pérez Gil',
      'Luis Gómez Ruiz',
    ])
  })

  it('muestra el 409 si se quita una persona con CPOs', async () => {
    const vista = await montarPersonas()
    vi.mocked(asignarPersonasServicio).mockRejectedValue(
      new ErrorApi(409, 'La persona tiene CPOs de este servicio.'),
    )

    await vista
      .findAll('button')
      .find((b) => b.text() === 'Elegir personas')!
      .trigger('click')
    await flushPromises()
    await vista.get('#persona-servicio-1').setValue(false)
    await vista.get('form[aria-label="Elegir personas del servicio"]').trigger('submit')
    await flushPromises()

    expect(asignarPersonasServicio).toHaveBeenCalledWith(5, [])
    expect(vista.get('[role="alert"]').text()).toBe('La persona tiene CPOs de este servicio.')
  })
})

describe('SeccionCposServicio', () => {
  it('lista las CPOs con su barra y la marca «Excedida»', async () => {
    const vista = await montarCpos()

    expect(listarCposServicio).toHaveBeenCalledWith(5)
    expect(vista.get('h3').text()).toBe('CPOs')
    const cpo = vista.get('li[data-cpo]')
    expect(cpo.get('a').attributes('href')).toBe('/cpos/7')
    expect(cpo.find('[role="progressbar"]').exists()).toBe(true)
    expect(cpo.get('[data-testid="excedida"]').text()).toBe('Excedida')
    expect(cpo.get('[data-testid="resumen-consumo"]').text()).toContain('Restantes: -2 h')
    const economico = cpo.get('[data-testid="economico"]')
    expect(economico.text()).toContain('Importe: 500,00 €')
    expect(economico.text()).toContain('Facturado: 600,00 €')
    expect(economico.text()).toContain('Pendiente de facturar: -100,00 €')
    expect(economico.get('[data-testid="pendiente-facturar"]').classes()).toContain(
      'text-destructive',
    )
    expect(cpo.text()).toContain('Soporte')
  })

  it('emite la lista de CPOs para el resto de la página', async () => {
    const vista = await montarCpos()

    const emitidas = vista.emitted('update:cpos') ?? []
    expect(emitidas[emitidas.length - 1]).toEqual([[CPO]])
  })

  it('crea una CPO solo con personas del servicio', async () => {
    const vista = await montarCpos()
    const creada: CpoDetalle = {
      ...CPO,
      id: 8,
      codigo: 'CPO-0',
      horas: 50,
      personas: [LUIS],
      horas_consumidas: 0,
      horas_restantes: 50,
      excedida: false,
      ...SIN_ECONOMICO,
      tarifa: 40,
      importe: 2000,
      pendiente_facturar: 2000,
      consumos: [],
    }
    vi.mocked(crearCpo).mockResolvedValue(creada)

    await vista
      .findAll('button')
      .find((b) => b.text() === 'Nueva CPO')!
      .trigger('click')
    const formulario = vista.get('form[aria-label="Crear CPO"]')
    expect(formulario.findAll('input[type="checkbox"]')).toHaveLength(2)
    await vista.get('#cpo-nueva-codigo').setValue(' CPO-0 ')
    await vista.get('#cpo-nueva-horas').setValue('50')
    await vista.get('#cpo-nueva-persona-2').setValue(true)
    await vista.get('#cpo-nueva-tarifa').setValue('40')
    await formulario.trigger('submit')
    await flushPromises()

    expect(crearCpo).toHaveBeenCalledWith({
      codigo: 'CPO-0',
      horas: 50,
      servicio_id: 5,
      personas: [2],
      ...SIN_ECONOMICO,
      tarifa: 40,
    })
    expect(vista.findAll('li[data-cpo] a').map((a) => a.text())).toEqual(['CPO-0', 'CPO-A'])
    expect(vista.find('form[aria-label="Crear CPO"]').exists()).toBe(false)
  })

  it('al crear valida los campos y muestra el detalle de la API', async () => {
    const vista = await montarCpos()
    await vista
      .findAll('button')
      .find((b) => b.text() === 'Nueva CPO')!
      .trigger('click')
    const formulario = vista.get('form[aria-label="Crear CPO"]')

    await formulario.trigger('submit')
    expect(crearCpo).not.toHaveBeenCalled()
    expect(formulario.findAll('[role="alert"]').map((a) => a.text())).toEqual([
      'El código es obligatorio.',
      'Las horas deben ser un número mayor que 0, con 2 decimales como mucho.',
      'Elige al menos una persona.',
    ])

    vi.mocked(crearCpo).mockRejectedValue(new ErrorApi(409, 'Ya existe una CPO con ese código.'))
    await vista.get('#cpo-nueva-codigo').setValue('CPO-A')
    await vista.get('#cpo-nueva-horas').setValue('5')
    await vista.get('#cpo-nueva-persona-1').setValue(true)
    await formulario.trigger('submit')
    await flushPromises()
    expect(formulario.get('[role="alert"]').text()).toBe('Ya existe una CPO con ese código.')
  })

  it('edita una CPO', async () => {
    const vista = await montarCpos()
    vi.mocked(actualizarCpo).mockResolvedValue({
      ...structuredClone(CPO),
      horas: 20,
      horas_restantes: 8,
      excedida: false,
      consumos: [],
    })

    await vista.get('button[aria-label="Editar la CPO CPO-A"]').trigger('click')
    expect((vista.get('#cpo-7-horas').element as HTMLInputElement).value).toBe('10')
    expect((vista.get('#cpo-7-tarifa').element as HTMLInputElement).value).toBe('50')
    expect((vista.get('#cpo-7-facturado').element as HTMLInputElement).value).toBe('600')
    await vista.get('#cpo-7-horas').setValue('20')
    await vista.get('#cpo-7-facturado').setValue('650,5')
    await vista.get('form[aria-label="Editar la CPO CPO-A"]').trigger('submit')
    await flushPromises()

    expect(actualizarCpo).toHaveBeenCalledWith(7, {
      codigo: 'CPO-A',
      horas: 20,
      personas: [1],
      descripcion: 'Soporte',
      tarifa: 50,
      facturado: 650.5,
      observaciones: null,
    })
    expect(vista.find('[data-testid="excedida"]').exists()).toBe(false)
  })

  it('sin personas en el servicio avisa al crear', async () => {
    const vista = await montarCpos([])
    await vista
      .findAll('button')
      .find((b) => b.text() === 'Nueva CPO')!
      .trigger('click')

    expect(vista.text()).toContain('Asocia antes alguna persona al servicio.')
  })
})
