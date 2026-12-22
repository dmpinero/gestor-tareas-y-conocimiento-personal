import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { clienteApi, ErrorApi } from '@/api/cliente'
import type { ElementoCatalogo } from '@/api/tipos'
import { colorEtiqueta } from '@/lib/coloresTarea'
import VistaSubestados from '../VistaSubestados.vue'

vi.mock('@/api/cliente', async (importarOriginal) => {
  const original = await importarOriginal<typeof import('@/api/cliente')>()
  return {
    ...original,
    clienteApi: {
      obtener: vi.fn<(...args: unknown[]) => unknown>(),
      crear: vi.fn<(...args: unknown[]) => unknown>(),
      actualizar: vi.fn<(...args: unknown[]) => unknown>(),
      eliminar: vi.fn<(...args: unknown[]) => unknown>(),
    },
  }
})

const SUBESTADOS: ElementoCatalogo[] = [
  { id: 1, nombre: 'Bloqueado' },
  { id: 2, nombre: 'En pausa' },
]

let contenedor: VueWrapper | undefined

async function montar(subestados: ElementoCatalogo[] = SUBESTADOS): Promise<VueWrapper> {
  vi.mocked(clienteApi.obtener).mockResolvedValue(structuredClone(subestados))
  const enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/ajustes', component: { template: '<div />' } },
      { path: '/ajustes/subestados', component: VistaSubestados },
    ],
  })
  await enrutador.push('/ajustes/subestados')
  contenedor = mount(VistaSubestados, {
    global: { plugins: [createPinia(), enrutador] },
    attachTo: document.body,
  })
  await flushPromises()
  return contenedor
}

const TABLA = 'table[aria-label="Subestados"]'

function nombres(vista: VueWrapper): string[] {
  return vista
    .findAll(`${TABLA} tbody tr[data-subestado] [data-testid="pildora-subestado"]`)
    .map((p) => p.text())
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

async function abrirAlta(vista: VueWrapper): Promise<HTMLFormElement> {
  await boton(vista, 'Nuevo subestado').trigger('click')
  await flushPromises()
  return formulario('Añadir subestado')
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

function alerta(form: HTMLFormElement): string | undefined {
  return form.querySelector('[role="alert"]')?.textContent?.trim()
}

function dialogo(): HTMLElement {
  const elemento = document.body.querySelector<HTMLElement>('[role="alertdialog"]')
  if (!elemento) throw new Error('No se abrió la confirmación')
  return elemento
}

function botonDialogo(texto: string): HTMLButtonElement {
  const encontrado = [...dialogo().querySelectorAll('button')].find(
    (b) => b.textContent?.trim() === texto,
  )
  if (!encontrado) throw new Error(`No se encontró el botón "${texto}"`)
  return encontrado
}

beforeEach(() => {
  vi.clearAllMocks()
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('VistaSubestados', () => {
  it('carga el catálogo y muestra cada subestado como píldora de su color', async () => {
    const vista = await montar()

    expect(clienteApi.obtener).toHaveBeenCalledWith('/subestados')
    expect(vista.get('h2').text()).toBe('Subestados')
    expect(nombres(vista)).toEqual(['Bloqueado', 'En pausa'])
    const pildora = vista.get('[data-testid="pildora-subestado"]')
    for (const clase of colorEtiqueta('Bloqueado').split(' ')) {
      expect(pildora.classes()).toContain(clase)
    }
    expect(vista.get('a[href="/ajustes"]').text()).toContain('Volver a Ajustes')
  })

  it('sin subestados lo indica', async () => {
    const vista = await montar([])

    expect(vista.text()).toContain('Todavía no hay subestados.')
    expect(vista.find(TABLA).exists()).toBe(false)
  })

  it('busca subestados y ordena al pulsar la cabecera', async () => {
    const vista = await montar()

    expect(vista.get('[data-contador]').text()).toBe('2 subestados')
    expect(vista.get('thead th').attributes('aria-sort')).toBe('ascending')

    await vista.get('input[type="search"]').setValue('pausa')
    expect(nombres(vista)).toEqual(['En pausa'])
    expect(vista.get('[data-contador]').text()).toBe('1 de 2 subestados')

    await vista.get('input[type="search"]').setValue('zz')
    expect(vista.get('[data-sin-resultados]').text()).toContain(
      'Ningún subestado coincide con «zz».',
    )

    await vista.get('input[type="search"]').setValue('')
    await vista.get('thead th button').trigger('click')
    expect(nombres(vista)).toEqual(['En pausa', 'Bloqueado'])
  })

  it('«Nuevo subestado» abre la modal y añade el subestado recortado por orden alfabético', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.crear).mockResolvedValue({ id: 3, nombre: 'Esperando cliente' })

    const form = await abrirAlta(vista)
    expect(form.querySelector('label')?.textContent?.trim()).toBe('Nombre del subestado')
    expect(document.activeElement).toBe(form.querySelector('input'))
    await escribir(form, '  Esperando cliente ')
    await enviar(form)

    expect(clienteApi.crear).toHaveBeenCalledWith('/subestados', { nombre: 'Esperando cliente' })
    expect(nombres(vista)).toEqual(['Bloqueado', 'En pausa', 'Esperando cliente'])
    expect(document.body.querySelector('form[aria-label="Añadir subestado"]')).toBeNull()
  })

  it('no envía un nombre vacío ni de más de 50 caracteres', async () => {
    const vista = await montar()

    const form = await abrirAlta(vista)
    await enviar(form)
    expect(alerta(form)).toBe('El nombre del subestado es obligatorio.')

    await escribir(form, 'a'.repeat(51))
    await enviar(form)
    expect(alerta(form)).toBe('El nombre del subestado no puede superar los 50 caracteres.')
    expect(form.querySelector('input')?.getAttribute('aria-invalid')).toBe('true')
    expect(clienteApi.crear).not.toHaveBeenCalled()
  })

  it('muestra en la modal el error de la API si el nombre ya existe', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.crear).mockRejectedValue(
      new ErrorApi(409, 'Ya existe un subestado llamado «bloqueado»'),
    )

    const form = await abrirAlta(vista)
    await escribir(form, 'bloqueado')
    await enviar(form)

    expect(alerta(form)).toBe('Ya existe un subestado llamado «bloqueado»')
    expect(nombres(vista)).toEqual(['Bloqueado', 'En pausa'])
  })

  it('renombra un subestado desde la modal, con su nombre ya escrito', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.actualizar).mockResolvedValue({ id: 1, nombre: 'Atascado' })

    await vista.get('button[aria-label="Renombrar subestado Bloqueado"]').trigger('click')
    await flushPromises()
    const form = formulario('Renombrar subestado Bloqueado')
    const campo = form.querySelector('input')!
    expect(campo.getAttribute('aria-label')).toBe('Nuevo nombre del subestado Bloqueado')
    expect(campo.value).toBe('Bloqueado')
    expect(document.activeElement).toBe(campo)
    await escribir(form, ' Atascado ')
    await enviar(form)

    expect(clienteApi.actualizar).toHaveBeenCalledWith('/subestados/1', { nombre: 'Atascado' })
    expect(nombres(vista)).toEqual(['Atascado', 'En pausa'])
    expect(document.body.querySelector('form[aria-label^="Renombrar"]')).toBeNull()
  })

  it('elimina un subestado tras confirmarlo y avisa de que sus tareas quedan sin él', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.eliminar).mockResolvedValue(undefined)

    await vista.get('button[aria-label="Eliminar subestado Bloqueado"]').trigger('click')
    await flushPromises()
    expect(dialogo().textContent).toContain('¿Eliminar el subestado Bloqueado?')
    expect(dialogo().textContent).toContain('Las tareas que lo tengan quedarán sin subestado.')
    botonDialogo('Eliminar').click()
    await flushPromises()

    expect(clienteApi.eliminar).toHaveBeenCalledWith('/subestados/1')
    expect(nombres(vista)).toEqual(['En pausa'])
    expect(document.body.querySelector('[role="alertdialog"]')).toBeNull()
  })

  it('cancelar la confirmación no elimina nada', async () => {
    const vista = await montar()

    await vista.get('button[aria-label="Eliminar subestado Bloqueado"]').trigger('click')
    await flushPromises()
    botonDialogo('Cancelar').click()
    await flushPromises()

    expect(clienteApi.eliminar).not.toHaveBeenCalled()
    expect(nombres(vista)).toEqual(['Bloqueado', 'En pausa'])
  })
})
