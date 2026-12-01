import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { crearServicio, listarServicios } from '@/api/servicios'
import type { Servicio } from '@/api/tipos'
import VistaServicios from '../VistaServicios.vue'

vi.mock('@/api/servicios', () => ({
  listarServicios: vi.fn<() => Promise<unknown>>(),
  crearServicio: vi.fn<(datos: unknown) => Promise<unknown>>(),
}))

const SERVICIOS: Servicio[] = [
  { id: 1, cliente: 'Acme', nombre: 'Hosting' },
  { id: 2, cliente: 'Zeta', nombre: 'Soporte' },
]
const FORM_ALTA = 'form[aria-label="Crear servicio"]'

let contenedor: VueWrapper | undefined

async function montar(servicios: Servicio[] = SERVICIOS): Promise<VueWrapper> {
  vi.mocked(listarServicios).mockResolvedValue(structuredClone(servicios))
  const enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/servicios', component: VistaServicios },
      { path: '/servicios/:id', component: { template: '<div />' } },
    ],
  })
  await enrutador.push('/servicios')
  contenedor = mount(VistaServicios, {
    global: { plugins: [createPinia(), enrutador] },
    attachTo: document.body,
  })
  await flushPromises()
  return contenedor
}

function enlaces(vista: VueWrapper): [string, string | undefined][] {
  return vista.findAll('ul[aria-label="Servicios"] a').map((a) => [a.text(), a.attributes('href')])
}

async function rellenar(vista: VueWrapper, cliente: string, nombre: string): Promise<void> {
  await vista.get('#cliente-servicio-nuevo').setValue(cliente)
  await vista.get('#nombre-servicio-nuevo').setValue(nombre)
  await vista.get(FORM_ALTA).trigger('submit')
  await flushPromises()
}

beforeEach(() => {
  vi.clearAllMocks()
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('VistaServicios', () => {
  it('carga los servicios y enlaza la página de cada uno', async () => {
    const vista = await montar()

    expect(listarServicios).toHaveBeenCalled()
    expect(vista.get('h2').text()).toBe('Servicios')
    expect(enlaces(vista)).toEqual([
      ['Acme – Hosting', '/servicios/1'],
      ['Zeta – Soporte', '/servicios/2'],
    ])
  })

  it('sin servicios lo indica', async () => {
    const vista = await montar([])

    expect(vista.text()).toContain('Todavía no hay servicios.')
    expect(vista.find('ul[aria-label="Servicios"]').exists()).toBe(false)
  })

  it('el formulario tiene los campos «Cliente» y «Nombre del servicio»', async () => {
    const vista = await montar()

    expect(vista.get('label[for="cliente-servicio-nuevo"]').text()).toBe('Cliente')
    expect(vista.get('label[for="nombre-servicio-nuevo"]').text()).toBe('Nombre del servicio')
  })

  it('crea un servicio con los datos recortados, lo añade a la lista y vacía el formulario', async () => {
    const vista = await montar()
    vi.mocked(crearServicio).mockResolvedValue({ id: 3, cliente: 'Beta', nombre: 'Web' })

    await rellenar(vista, '  Beta ', ' Web  ')

    expect(crearServicio).toHaveBeenCalledWith({ cliente: 'Beta', nombre: 'Web' })
    expect(enlaces(vista)).toEqual([
      ['Acme – Hosting', '/servicios/1'],
      ['Beta – Web', '/servicios/3'],
      ['Zeta – Soporte', '/servicios/2'],
    ])
    expect((vista.get('#cliente-servicio-nuevo').element as HTMLInputElement).value).toBe('')
    expect((vista.get('#nombre-servicio-nuevo').element as HTMLInputElement).value).toBe('')
  })

  it('muestra los errores de validación sin llamar a la API', async () => {
    const vista = await montar()

    await rellenar(vista, '   ', 'x'.repeat(201))

    expect(crearServicio).not.toHaveBeenCalled()
    const alertas = vista.findAll('[role="alert"]').map((a) => a.text())
    expect(alertas).toEqual([
      'El cliente es obligatorio.',
      'El nombre del servicio no puede superar los 200 caracteres.',
    ])
    expect(vista.get('#cliente-servicio-nuevo').attributes('aria-invalid')).toBe('true')
  })

  it('muestra el detalle de la API si el servicio ya existe (409) y conserva los datos', async () => {
    const vista = await montar()
    vi.mocked(crearServicio).mockRejectedValue(
      new ErrorApi(409, 'Ya existe un servicio con ese cliente y nombre.'),
    )

    await rellenar(vista, 'Acme', 'Hosting')

    expect(vista.get('[role="alert"]').text()).toBe(
      'Ya existe un servicio con ese cliente y nombre.',
    )
    expect((vista.get('#cliente-servicio-nuevo').element as HTMLInputElement).value).toBe('Acme')
    expect(enlaces(vista)).toHaveLength(2)
  })
})
