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

const FORM_ALTA = 'form[aria-label="Crear persona"]'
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
  return vista.findAll('[data-persona] a').map((a) => a.text())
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
  it('lista las personas, cada una enlazada a su histórico', async () => {
    const vista = await montar()

    expect(vista.get('h2').text()).toBe('Personas')
    expect(nombres(vista)).toEqual(['Ana Pérez Gil', 'Luis Gómez Ruiz'])
    expect(vista.get('[data-persona] a').attributes('href')).toBe('/personas/1')
  })

  it('crea una persona con el nombre recortado', async () => {
    const vista = await montar()
    vi.mocked(crearPersona).mockResolvedValue({ id: 3, nombre: 'Bea Sanz Mora' })

    await vista.get('#nombre-persona-nueva').setValue('  Bea Sanz Mora ')
    await vista.get(FORM_ALTA).trigger('submit')
    await flushPromises()

    expect(crearPersona).toHaveBeenCalledWith('Bea Sanz Mora')
    expect(nombres(vista)).toEqual(['Ana Pérez Gil', 'Bea Sanz Mora', 'Luis Gómez Ruiz'])
    expect((vista.get('#nombre-persona-nueva').element as HTMLInputElement).value).toBe('')
  })

  it('sin nombre muestra el error sin llamar a la API', async () => {
    const vista = await montar()

    await vista.get(FORM_ALTA).trigger('submit')

    expect(crearPersona).not.toHaveBeenCalled()
    expect(vista.get('[role="alert"]').text()).toBe('El nombre es obligatorio.')
  })

  it('muestra el detalle de la API si el nombre ya existe (409)', async () => {
    const vista = await montar()
    vi.mocked(crearPersona).mockRejectedValue(
      new ErrorApi(409, 'Ya existe una persona con ese nombre.'),
    )

    await vista.get('#nombre-persona-nueva').setValue('ana pérez gil')
    await vista.get(FORM_ALTA).trigger('submit')
    await flushPromises()

    expect(vista.get('[role="alert"]').text()).toBe('Ya existe una persona con ese nombre.')
    expect(nombres(vista)).toHaveLength(2)
  })

  it('renombra una persona', async () => {
    const vista = await montar()
    vi.mocked(renombrarPersona).mockResolvedValue({ id: 1, nombre: 'Ana Pérez López' })

    await vista.get('button[aria-label="Renombrar a Ana Pérez Gil"]').trigger('click')
    await vista.get('#nombre-persona-1').setValue('Ana Pérez López')
    await vista.get('form[aria-label="Renombrar a Ana Pérez Gil"]').trigger('submit')
    await flushPromises()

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
