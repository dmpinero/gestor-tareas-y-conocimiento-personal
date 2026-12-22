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
  { id: 1, cliente: 'Acme', nombre: 'Soporte' },
  { id: 2, cliente: 'Zeta', nombre: 'Hosting' },
]
const TABLA = 'table[aria-label="Servicios"]'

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

/** Cliente y servicio de cada fila, en el orden en que se ven. */
function filas(vista: VueWrapper): [string, string][] {
  return vista
    .findAll(`${TABLA} tbody tr`)
    .map((fila) => fila.findAll('td').map((celda) => celda.text()) as [string, string])
}

function boton(vista: VueWrapper, texto: string) {
  const encontrado = vista.findAll('button').find((b) => b.text() === texto)
  if (!encontrado) throw new Error(`No se encontró el botón "${texto}"`)
  return encontrado
}

/** El formulario de la modal de alta, que se monta en el <body>. */
async function abrirAlta(vista: VueWrapper): Promise<HTMLFormElement> {
  await boton(vista, 'Nuevo servicio').trigger('click')
  await flushPromises()
  const form = document.body.querySelector<HTMLFormElement>('form[aria-label="Crear servicio"]')
  if (!form) throw new Error('No se abrió el formulario "Crear servicio"')
  return form
}

async function escribir(form: HTMLFormElement, id: string, texto: string): Promise<void> {
  const campo = form.querySelector<HTMLInputElement>(`#${id}`)!
  campo.value = texto
  campo.dispatchEvent(new Event('input', { bubbles: true }))
  await flushPromises()
}

async function rellenar(form: HTMLFormElement, cliente: string, nombre: string): Promise<void> {
  await escribir(form, 'cliente-servicio-nuevo', cliente)
  await escribir(form, 'nombre-servicio-nuevo', nombre)
  form.requestSubmit()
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
  it('lista los servicios en la tabla común, cada uno enlazado a su página', async () => {
    const vista = await montar()

    expect(listarServicios).toHaveBeenCalled()
    expect(vista.get('h2').text()).toBe('Servicios')
    expect(filas(vista)).toEqual([
      ['Acme', 'Soporte'],
      ['Zeta', 'Hosting'],
    ])
    const enlaces = vista.findAll(`${TABLA} tbody a`)
    expect(enlaces.map((a) => [a.text(), a.attributes('href')])).toEqual([
      ['Soporte', '/servicios/1'],
      ['Hosting', '/servicios/2'],
    ])
    expect(vista.get('[data-contador]').text()).toBe('2 servicios')
    expect(vista.get('thead th').attributes('aria-sort')).toBe('ascending')
  })

  it('sin servicios lo indica', async () => {
    const vista = await montar([])

    expect(vista.text()).toContain('Todavía no hay servicios.')
    expect(vista.find(TABLA).exists()).toBe(false)
  })

  it('busca por cliente o servicio y ordena al pulsar las cabeceras', async () => {
    const vista = await montar()

    await vista.get('input[type="search"]').setValue('hosting')
    expect(filas(vista)).toEqual([['Zeta', 'Hosting']])
    expect(vista.get('[data-contador]').text()).toBe('1 de 2 servicios')

    await vista.get('input[type="search"]').setValue('nada')
    expect(vista.get('[data-sin-resultados]').text()).toContain(
      'Ningún servicio coincide con «nada».',
    )

    await vista.get('input[type="search"]').setValue('')
    const cabeceras = vista.findAll('thead th button')
    await cabeceras[1]!.trigger('click')
    expect(filas(vista)).toEqual([
      ['Zeta', 'Hosting'],
      ['Acme', 'Soporte'],
    ])
    await cabeceras[0]!.trigger('click')
    await cabeceras[0]!.trigger('click')
    expect(filas(vista)).toEqual([
      ['Zeta', 'Hosting'],
      ['Acme', 'Soporte'],
    ])
  })

  it('la modal de alta tiene los campos «Cliente» y «Nombre del servicio»', async () => {
    const vista = await montar()

    const form = await abrirAlta(vista)

    expect(form.querySelector('label[for="cliente-servicio-nuevo"]')?.textContent?.trim()).toBe(
      'Cliente',
    )
    expect(form.querySelector('label[for="nombre-servicio-nuevo"]')?.textContent?.trim()).toBe(
      'Nombre del servicio',
    )
    expect(document.activeElement?.id).toBe('cliente-servicio-nuevo')
  })

  it('crea un servicio con los datos recortados, lo añade a la tabla y cierra la modal', async () => {
    const vista = await montar()
    vi.mocked(crearServicio).mockResolvedValue({ id: 3, cliente: 'Beta', nombre: 'Web' })

    await rellenar(await abrirAlta(vista), '  Beta ', ' Web  ')

    expect(crearServicio).toHaveBeenCalledWith({ cliente: 'Beta', nombre: 'Web' })
    expect(filas(vista)).toEqual([
      ['Acme', 'Soporte'],
      ['Beta', 'Web'],
      ['Zeta', 'Hosting'],
    ])
    expect(document.body.querySelector('form[aria-label="Crear servicio"]')).toBeNull()
  })

  it('muestra los errores de validación en la modal sin llamar a la API', async () => {
    const vista = await montar()

    const form = await abrirAlta(vista)
    await rellenar(form, '   ', 'x'.repeat(201))

    expect(crearServicio).not.toHaveBeenCalled()
    const alertas = [...form.querySelectorAll('[role="alert"]')].map((a) => a.textContent?.trim())
    expect(alertas).toEqual([
      'El cliente es obligatorio.',
      'El nombre del servicio no puede superar los 200 caracteres.',
    ])
    expect(form.querySelector('#cliente-servicio-nuevo')?.getAttribute('aria-invalid')).toBe('true')
  })

  it('muestra en la modal el detalle de la API si el servicio ya existe (409) y conserva los datos', async () => {
    const vista = await montar()
    vi.mocked(crearServicio).mockRejectedValue(
      new ErrorApi(409, 'Ya existe un servicio con ese cliente y nombre.'),
    )

    const form = await abrirAlta(vista)
    await rellenar(form, 'Acme', 'Soporte')

    expect(form.querySelector('[role="alert"]')?.textContent?.trim()).toBe(
      'Ya existe un servicio con ese cliente y nombre.',
    )
    expect(form.querySelector<HTMLInputElement>('#cliente-servicio-nuevo')!.value).toBe('Acme')
    expect(filas(vista)).toHaveLength(2)
  })
})
