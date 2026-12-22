import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { clienteApi, ErrorApi } from '@/api/cliente'
import type { CodigoServicio } from '@/api/tipos'
import VistaCodigosServicio from '../VistaCodigosServicio.vue'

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

const CODIGOS: CodigoServicio[] = [
  { id: 1, nombre: 'AXAS0024' },
  { id: 2, nombre: 'AXAS0026' },
]
const TABLA = 'table[aria-label="Códigos de servicio"]'

let contenedor: VueWrapper | undefined

async function montar(codigos: CodigoServicio[] = CODIGOS): Promise<VueWrapper> {
  vi.mocked(clienteApi.obtener).mockResolvedValue(structuredClone(codigos))
  const enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/ajustes', component: { template: '<div />' } },
      { path: '/ajustes/codigos-servicio', component: VistaCodigosServicio },
    ],
  })
  await enrutador.push('/ajustes/codigos-servicio')
  contenedor = mount(VistaCodigosServicio, {
    global: { plugins: [createPinia(), enrutador] },
    attachTo: document.body,
  })
  await flushPromises()
  return contenedor
}

function nombres(vista: VueWrapper): string[] {
  return vista
    .findAll(`${TABLA} tbody tr[data-codigo-servicio] [data-testid="nombre-codigo-servicio"]`)
    .map((n) => n.text())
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
  await boton(vista, 'Nuevo código').trigger('click')
  await flushPromises()
  return formulario('Añadir código de servicio')
}

async function abrirRenombrado(vista: VueWrapper, codigo: string): Promise<HTMLFormElement> {
  await vista.get(`button[aria-label="Renombrar código de servicio ${codigo}"]`).trigger('click')
  await flushPromises()
  return formulario(`Renombrar código de servicio ${codigo}`)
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

describe('VistaCodigosServicio', () => {
  it('carga el catálogo y lo muestra en la tabla común', async () => {
    const vista = await montar()

    expect(clienteApi.obtener).toHaveBeenCalledWith('/codigos-servicio')
    expect(vista.get('h2').text()).toBe('Códigos de servicio')
    expect(nombres(vista)).toEqual(['AXAS0024', 'AXAS0026'])
    expect(vista.get('[data-contador]').text()).toBe('2 códigos de servicio')
    expect(vista.get('thead th').attributes('aria-sort')).toBe('ascending')
    expect(vista.get('a[href="/ajustes"]').text()).toContain('Volver a Ajustes')
  })

  it('sin códigos lo indica', async () => {
    const vista = await montar([])

    expect(vista.text()).toContain('Todavía no hay códigos de servicio.')
    expect(vista.find(TABLA).exists()).toBe(false)
  })

  it('busca códigos y ordena al pulsar la cabecera', async () => {
    const vista = await montar()

    await vista.get('input[type="search"]').setValue('0026')
    expect(nombres(vista)).toEqual(['AXAS0026'])
    expect(vista.get('[data-contador]').text()).toBe('1 de 2 códigos de servicio')

    await vista.get('input[type="search"]').setValue('zz')
    expect(vista.get('[data-sin-resultados]').text()).toContain(
      'Ningún código de servicio coincide con «zz».',
    )

    await vista.get('input[type="search"]').setValue('')
    await vista.get('thead th button').trigger('click')
    expect(nombres(vista)).toEqual(['AXAS0026', 'AXAS0024'])
  })

  it('«Nuevo código» abre la modal y añade el código recortado por orden alfabético', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.crear).mockResolvedValue({ id: 3, nombre: 'AXAS0025' })

    const form = await abrirAlta(vista)
    expect(form.querySelector('label')?.textContent?.trim()).toBe('Código de servicio')
    expect(document.activeElement).toBe(form.querySelector('input'))
    await escribir(form, '  AXAS0025 ')
    await enviar(form)

    expect(clienteApi.crear).toHaveBeenCalledWith('/codigos-servicio', { nombre: 'AXAS0025' })
    expect(nombres(vista)).toEqual(['AXAS0024', 'AXAS0025', 'AXAS0026'])
    expect(document.body.querySelector('form[aria-label="Añadir código de servicio"]')).toBeNull()
    expect(vista.find('[role="alert"]').exists()).toBe(false)
  })

  it.each([
    ['', 'El código de servicio debe tener al menos 2 caracteres.'],
    ['A', 'El código de servicio debe tener al menos 2 caracteres.'],
    ['A'.repeat(21), 'El código de servicio no puede superar los 20 caracteres.'],
    ['AX AS', 'El código de servicio no puede contener espacios.'],
  ])('no envía «%s» y explica por qué en la modal', async (nombre, mensaje) => {
    const vista = await montar()

    const form = await abrirAlta(vista)
    await escribir(form, nombre)
    await enviar(form)

    expect(alerta(form)).toBe(mensaje)
    expect(form.querySelector('input')?.getAttribute('aria-invalid')).toBe('true')
    expect(clienteApi.crear).not.toHaveBeenCalled()
    expect(nombres(vista)).toEqual(['AXAS0024', 'AXAS0026'])
  })

  it('muestra en la modal el error de la API si el código ya existe', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.crear).mockRejectedValue(
      new ErrorApi(409, 'Ya existe un código de servicio llamado «axas0024»'),
    )

    const form = await abrirAlta(vista)
    await escribir(form, 'axas0024')
    await enviar(form)

    expect(alerta(form)).toBe('Ya existe un código de servicio llamado «axas0024»')
    expect(nombres(vista)).toEqual(['AXAS0024', 'AXAS0026'])
    expect(form.querySelector('input')!.value).toBe('axas0024')
  })

  it('renombra un código desde la modal, con su nombre ya escrito', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.actualizar).mockResolvedValue({ id: 1, nombre: 'AXAS0099' })

    const form = await abrirRenombrado(vista, 'AXAS0024')
    const campo = form.querySelector('input')!
    expect(campo.getAttribute('aria-label')).toBe('Nuevo nombre del código de servicio AXAS0024')
    expect(campo.value).toBe('AXAS0024')
    expect(document.activeElement).toBe(campo)
    await escribir(form, ' AXAS0099 ')
    await enviar(form)

    expect(clienteApi.actualizar).toHaveBeenCalledWith('/codigos-servicio/1', {
      nombre: 'AXAS0099',
    })
    expect(nombres(vista)).toEqual(['AXAS0026', 'AXAS0099'])
    expect(document.body.querySelector('form[aria-label^="Renombrar"]')).toBeNull()
  })

  it('no renombra a un nombre inválido', async () => {
    const vista = await montar()

    const form = await abrirRenombrado(vista, 'AXAS0024')
    await escribir(form, 'AX AS')
    await enviar(form)

    expect(alerta(form)).toBe('El código de servicio no puede contener espacios.')
    expect(clienteApi.actualizar).not.toHaveBeenCalled()
  })

  it('cancelar la edición deja el nombre como estaba', async () => {
    const vista = await montar()

    const form = await abrirRenombrado(vista, 'AXAS0024')
    const cancelar = [...form.querySelectorAll('button')].find(
      (b) => b.textContent?.trim() === 'Cancelar',
    )!
    cancelar.click()
    await flushPromises()

    expect(clienteApi.actualizar).not.toHaveBeenCalled()
    expect(nombres(vista)).toEqual(['AXAS0024', 'AXAS0026'])
    expect(document.body.querySelector('form[aria-label^="Renombrar"]')).toBeNull()
  })

  it('elimina un código tras confirmarlo', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.eliminar).mockResolvedValue(undefined)

    await vista.get('button[aria-label="Eliminar código de servicio AXAS0024"]').trigger('click')
    await flushPromises()
    expect(dialogo().textContent).toContain('¿Eliminar el código de servicio AXAS0024?')
    botonDialogo('Eliminar').click()
    await flushPromises()

    expect(clienteApi.eliminar).toHaveBeenCalledWith('/codigos-servicio/1')
    expect(nombres(vista)).toEqual(['AXAS0026'])
    expect(document.body.querySelector('[role="alertdialog"]')).toBeNull()
  })

  it('si eliminar falla lo muestra en la confirmación y no lo quita', async () => {
    const vista = await montar()
    vi.mocked(clienteApi.eliminar).mockRejectedValue(new ErrorApi(404, 'No existe'))

    await vista.get('button[aria-label="Eliminar código de servicio AXAS0024"]').trigger('click')
    await flushPromises()
    botonDialogo('Eliminar').click()
    await flushPromises()

    expect(dialogo().textContent).toContain('No existe')
    expect(nombres(vista)).toEqual(['AXAS0024', 'AXAS0026'])
  })

  it('cancelar la confirmación no elimina nada', async () => {
    const vista = await montar()

    await vista.get('button[aria-label="Eliminar código de servicio AXAS0024"]').trigger('click')
    await flushPromises()
    botonDialogo('Cancelar').click()
    await flushPromises()

    expect(clienteApi.eliminar).not.toHaveBeenCalled()
    expect(nombres(vista)).toEqual(['AXAS0024', 'AXAS0026'])
  })
})
