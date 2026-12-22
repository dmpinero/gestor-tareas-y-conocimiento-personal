import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { crearPersona, eliminarPersona, listarPersonas, renombrarPersona } from '@/api/personas'
import VistaPersonas from '../VistaPersonas.vue'

vi.mock('@/api/personas', () => ({
  listarPersonas: vi.fn<() => Promise<unknown>>(),
  crearPersona: vi.fn<(nombre: string) => Promise<unknown>>(),
  renombrarPersona: vi.fn<(id: number, nombre: string) => Promise<unknown>>(),
  eliminarPersona: vi.fn<(id: number) => Promise<unknown>>(),
}))

let contenedor: VueWrapper | undefined

async function montar(): Promise<VueWrapper> {
  const enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/personas', component: VistaPersonas },
      { path: '/personas/:id', component: { template: '<div />' } },
    ],
  })
  await enrutador.push('/personas')
  contenedor = mount(VistaPersonas, {
    global: { plugins: [createPinia(), enrutador] },
    attachTo: document.body,
  })
  await flushPromises()
  return contenedor
}

function nombres(vista: VueWrapper): string[] {
  return vista.findAll('table[aria-label="Personas"] tbody tr a').map((a) => a.text())
}

function boton(vista: VueWrapper, texto: string) {
  const encontrado = vista.findAll('button').find((b) => b.text() === texto)
  if (!encontrado) throw new Error(`No se encontró el botón "${texto}"`)
  return encontrado
}

/** El formulario de la modal (alta o renombrado), que se monta en el <body>. */
function formulario(etiqueta: string): HTMLFormElement {
  const form = document.body.querySelector<HTMLFormElement>(`form[aria-label="${etiqueta}"]`)
  if (!form) throw new Error(`No se abrió el formulario "${etiqueta}"`)
  return form
}

async function escribir(form: HTMLFormElement, texto: string): Promise<void> {
  const campo = form.querySelector<HTMLInputElement>('input')!
  campo.value = texto
  campo.dispatchEvent(new Event('input', { bubbles: true }))
  await flushPromises()
}

async function enviar(form: HTMLFormElement): Promise<void> {
  form.requestSubmit()
  await flushPromises()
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

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(listarPersonas).mockResolvedValue([
    { id: 1, nombre: 'Ana Pérez Gil' },
    { id: 2, nombre: 'Luis Gómez Ruiz' },
  ])
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('VistaPersonas', () => {
  it('lista las personas en la tabla común, cada una enlazada a su histórico', async () => {
    const vista = await montar()

    expect(vista.get('h2').text()).toBe('Personas')
    expect(nombres(vista)).toEqual(['Ana Pérez Gil', 'Luis Gómez Ruiz'])
    expect(vista.get('table[aria-label="Personas"] tbody tr a').attributes('href')).toBe(
      '/personas/1',
    )
    expect(vista.get('[data-contador]').text()).toBe('2 personas')
    expect(vista.get('thead th').attributes('aria-sort')).toBe('ascending')
  })

  it('busca personas y ordena por nombre', async () => {
    const vista = await montar()

    await vista.get('input[type="search"]').setValue('gomez')
    expect(nombres(vista)).toEqual(['Luis Gómez Ruiz'])
    expect(vista.get('[data-contador]').text()).toBe('1 de 2 personas')

    await vista.get('input[type="search"]').setValue('')
    await vista.get('thead th button').trigger('click')
    expect(nombres(vista)).toEqual(['Luis Gómez Ruiz', 'Ana Pérez Gil'])
  })

  it('«Nueva persona» abre la modal y crea la persona con el nombre recortado', async () => {
    const vista = await montar()
    vi.mocked(crearPersona).mockResolvedValue({ id: 3, nombre: 'Bea Sanz Mora' })

    await boton(vista, 'Nueva persona').trigger('click')
    await flushPromises()
    const form = formulario('Crear persona')
    expect(form.textContent).toContain('Nombre y apellidos')
    await escribir(form, '  Bea Sanz Mora ')
    await enviar(form)

    expect(crearPersona).toHaveBeenCalledWith('Bea Sanz Mora')
    expect(nombres(vista)).toEqual(['Ana Pérez Gil', 'Bea Sanz Mora', 'Luis Gómez Ruiz'])
    expect(document.body.querySelector('form[aria-label="Crear persona"]')).toBeNull()
  })

  it('sin nombre muestra el error en la modal sin llamar a la API', async () => {
    const vista = await montar()

    await boton(vista, 'Nueva persona').trigger('click')
    await flushPromises()
    const form = formulario('Crear persona')
    await enviar(form)

    expect(crearPersona).not.toHaveBeenCalled()
    expect(form.querySelector('[role="alert"]')?.textContent?.trim()).toBe(
      'El nombre es obligatorio.',
    )
  })

  it('muestra en la modal el detalle de la API si el nombre ya existe (409)', async () => {
    const vista = await montar()
    vi.mocked(crearPersona).mockRejectedValue(
      new ErrorApi(409, 'Ya existe una persona con ese nombre.'),
    )

    await boton(vista, 'Nueva persona').trigger('click')
    await flushPromises()
    const form = formulario('Crear persona')
    await escribir(form, 'ana pérez gil')
    await enviar(form)

    expect(form.querySelector('[role="alert"]')?.textContent?.trim()).toBe(
      'Ya existe una persona con ese nombre.',
    )
    expect(nombres(vista)).toHaveLength(2)
  })

  it('renombra una persona desde la modal, con su nombre ya escrito', async () => {
    const vista = await montar()
    vi.mocked(renombrarPersona).mockResolvedValue({ id: 1, nombre: 'Ana Pérez López' })

    await vista.get('button[aria-label="Renombrar a Ana Pérez Gil"]').trigger('click')
    await flushPromises()
    const form = formulario('Renombrar a Ana Pérez Gil')
    expect(form.querySelector('input')!.value).toBe('Ana Pérez Gil')
    await escribir(form, 'Ana Pérez López')
    await enviar(form)

    expect(renombrarPersona).toHaveBeenCalledWith(1, 'Ana Pérez López')
    expect(nombres(vista)).toEqual(['Ana Pérez López', 'Luis Gómez Ruiz'])
  })

  it('eliminar pide confirmación y muestra el 409 si está en uso', async () => {
    const vista = await montar()
    vi.mocked(eliminarPersona).mockRejectedValue(
      new ErrorApi(409, 'La persona está en uso y no puede eliminarse.'),
    )

    await vista.get('button[aria-label="Eliminar a Ana Pérez Gil"]').trigger('click')
    await flushPromises()
    expect(dialogo().textContent).toContain('¿Eliminar a Ana Pérez Gil?')
    botonDialogo('Eliminar').click()
    await flushPromises()

    expect(eliminarPersona).toHaveBeenCalledWith(1)
    expect(dialogo().textContent).toContain('La persona está en uso y no puede eliminarse.')
    expect(nombres(vista)).toHaveLength(2)
  })

  it('al confirmar elimina la persona de la lista', async () => {
    const vista = await montar()
    vi.mocked(eliminarPersona).mockResolvedValue(undefined)

    await vista.get('button[aria-label="Eliminar a Luis Gómez Ruiz"]').trigger('click')
    await flushPromises()
    botonDialogo('Eliminar').click()
    await flushPromises()

    expect(nombres(vista)).toEqual(['Ana Pérez Gil'])
  })
})
