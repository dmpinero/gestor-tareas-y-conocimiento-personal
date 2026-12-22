import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { actualizarDiagrama, crearDiagrama, eliminarDiagrama, listarDiagramas } from '@/api/gantt'
import type { DiagramaGanttResumen } from '@/api/tipos'
import VistaDiagramasGantt from '../VistaDiagramasGantt.vue'

vi.mock('@/api/gantt', () => ({
  listarDiagramas: vi.fn<() => Promise<unknown>>(),
  crearDiagrama: vi.fn<(datos: unknown) => Promise<unknown>>(),
  actualizarDiagrama: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
  eliminarDiagrama: vi.fn<(id: number) => Promise<unknown>>(),
}))

const DIAGRAMAS: DiagramaGanttResumen[] = [
  {
    id: 1,
    nombre: 'Migración',
    descripcion: 'Paso a la nube',
    num_tareas: 3,
    inicio: '2026-12-07',
    fin: '2026-12-18',
    actualizado: '2026-12-04T10:15:00',
  },
  {
    id: 2,
    nombre: 'Vacío',
    descripcion: null,
    num_tareas: 0,
    inicio: null,
    fin: null,
    actualizado: '2026-12-01T08:00:00',
  },
]

let contenedor: VueWrapper | undefined

async function montar(): Promise<VueWrapper> {
  const enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/gantt', component: VistaDiagramasGantt },
      { path: '/gantt/:id', component: { template: '<div />' } },
    ],
  })
  await enrutador.push('/gantt')
  contenedor = mount(VistaDiagramasGantt, {
    global: { plugins: [enrutador] },
    attachTo: document.body,
  })
  await flushPromises()
  return contenedor
}

function filas(vista: VueWrapper): string[][] {
  return vista.findAll('tr[data-diagrama]').map((fila) =>
    fila
      .findAll('td')
      .slice(0, 6)
      .map((celda) => celda.text()),
  )
}

function nombres(vista: VueWrapper): string[] {
  return vista.findAll('tr[data-diagrama] a').map((enlace) => enlace.text())
}

function cabecera(vista: VueWrapper, titulo: string) {
  const th = vista.findAll('thead th').find((celda) => celda.text() === titulo)
  if (!th) throw new Error(`No hay columna "${titulo}"`)
  return th
}

async function ordenar(vista: VueWrapper, titulo: string): Promise<void> {
  await cabecera(vista, titulo).get('button').trigger('click')
}

function formulario(nombre: string): HTMLFormElement {
  const elemento = document.body.querySelector<HTMLFormElement>(`form[aria-label="${nombre}"]`)
  if (!elemento) throw new Error(`No se abrió el formulario "${nombre}"`)
  return elemento
}

// Los campos (useVModel pasivo) propagan el valor en el siguiente ciclo.
async function escribir(
  campo: HTMLInputElement | HTMLTextAreaElement,
  valor: string,
): Promise<void> {
  campo.value = valor
  campo.dispatchEvent(new Event('input'))
  await flushPromises()
}

function botonDialogo(texto: string): HTMLButtonElement {
  const dialogo = document.body.querySelector<HTMLElement>('[role="alertdialog"]')
  const boton = [...(dialogo?.querySelectorAll('button') ?? [])].find(
    (b) => b.textContent?.trim() === texto,
  )
  if (!boton) throw new Error(`No se encontró el botón "${texto}"`)
  return boton
}

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(listarDiagramas).mockResolvedValue(DIAGRAMAS)
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('VistaDiagramasGantt', () => {
  it('lista los diagramas en una tabla, cada uno enlazado a su editor', async () => {
    const vista = await montar()

    expect(vista.get('h2').text()).toBe('Gantt')
    expect(filas(vista)).toEqual([
      ['Migración', 'Paso a la nube', '3', '07/12/2026', '18/12/2026', '04/12/2026 10:15:00'],
      ['Vacío', '—', '0', '—', '—', '01/12/2026 08:00:00'],
    ])
    expect(vista.get('tr[data-diagrama] a').attributes('href')).toBe('/gantt/1')
  })

  it('la tabla es la común, ordenada por nombre y con «Nuevo diagrama» en su barra', async () => {
    const vista = await montar()

    expect(vista.find('[data-tabla-datos] table[aria-label="Diagramas de Gantt"]').exists()).toBe(
      true,
    )
    expect(vista.get('[data-contador]').text()).toBe('2 diagramas')
    expect(cabecera(vista, 'Nombre').attributes('aria-sort')).toBe('ascending')
    expect(vista.get('button[data-testid="nuevo-diagrama"]').text()).toBe('Nuevo diagrama')
  })

  it('busca por nombre y descripción sin distinguir acentos, con el contador', async () => {
    const vista = await montar()

    await vista.get('input[type="search"]').setValue('vacio')
    expect(nombres(vista)).toEqual(['Vacío'])
    expect(vista.get('[data-contador]').text()).toBe('1 de 2 diagramas')

    await vista.get('input[type="search"]').setValue('nube')
    expect(nombres(vista)).toEqual(['Migración'])

    await vista.get('input[type="search"]').setValue('nada')
    expect(vista.get('[data-sin-resultados]').text()).toContain(
      'Ningún diagrama coincide con «nada».',
    )
  })

  it('ordena por cada columna, con las fechas y descripciones vacías al final', async () => {
    const vista = await montar()

    await ordenar(vista, 'Nombre')
    expect(nombres(vista)).toEqual(['Vacío', 'Migración'])
    await ordenar(vista, 'Tareas')
    expect(nombres(vista)).toEqual(['Vacío', 'Migración'])
    await ordenar(vista, 'Tareas')
    expect(nombres(vista)).toEqual(['Migración', 'Vacío'])
    await ordenar(vista, 'Actualizado')
    expect(nombres(vista)).toEqual(['Vacío', 'Migración'])

    for (const columna of ['Descripción', 'Inicio', 'Fin']) {
      await ordenar(vista, columna)
      expect(nombres(vista)).toEqual(['Migración', 'Vacío'])
      await ordenar(vista, columna)
      expect(nombres(vista)).toEqual(['Migración', 'Vacío'])
    }
  })

  it('sin diagramas muestra el estado vacío', async () => {
    vi.mocked(listarDiagramas).mockResolvedValue([])
    const vista = await montar()

    expect(vista.text()).toContain('Todavía no hay diagramas.')
    expect(vista.find('table').exists()).toBe(false)
  })

  it('muestra el error si no se puede cargar la lista', async () => {
    vi.mocked(listarDiagramas).mockRejectedValue(new ErrorApi(500, 'Error interno'))
    const vista = await montar()

    expect(vista.get('[role="alert"]').text()).toBe('Error interno')
  })

  it('crea un diagrama con los datos recortados y recarga la lista', async () => {
    const vista = await montar()
    vi.mocked(crearDiagrama).mockResolvedValue({
      id: 3,
      nombre: 'Plan',
      descripcion: null,
      actualizado: '2026-12-04T11:00:00',
      colores: { tarea: '#3b82f6', subtarea: '#0ea5e9', resumen: '#059669', hito: '#9333ea' },
      tareas: [],
      enlaces: [],
    })

    await vista.get('button[data-testid="nuevo-diagrama"]').trigger('click')
    await flushPromises()
    const form = formulario('Crear diagrama')
    await escribir(form.querySelector('#diagrama-nuevo-nombre')!, '  Plan  ')
    form.dispatchEvent(new Event('submit'))
    await flushPromises()

    expect(crearDiagrama).toHaveBeenCalledWith({ nombre: 'Plan', descripcion: null })
    expect(listarDiagramas).toHaveBeenCalledTimes(2)
    expect(document.body.querySelector('form[aria-label="Crear diagrama"]')).toBeNull()
  })

  it('sin nombre no llama a la API y el 409 se muestra dentro del formulario', async () => {
    const vista = await montar()
    vi.mocked(crearDiagrama).mockRejectedValue(
      new ErrorApi(409, 'Ya existe un diagrama con ese nombre.'),
    )

    await vista.get('button[data-testid="nuevo-diagrama"]').trigger('click')
    await flushPromises()
    const form = formulario('Crear diagrama')
    form.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(crearDiagrama).not.toHaveBeenCalled()
    expect(form.textContent).toContain('El nombre es obligatorio.')

    await escribir(form.querySelector('#diagrama-nuevo-nombre')!, 'migración')
    form.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(formulario('Crear diagrama').textContent).toContain(
      'Ya existe un diagrama con ese nombre.',
    )
  })

  it('edita el nombre y la descripción de un diagrama', async () => {
    const vista = await montar()
    vi.mocked(actualizarDiagrama).mockResolvedValue({
      id: 1,
      nombre: 'Migración 2027',
      descripcion: null,
      actualizado: '2026-12-04T11:00:00',
      colores: { tarea: '#3b82f6', subtarea: '#0ea5e9', resumen: '#059669', hito: '#9333ea' },
      tareas: [],
      enlaces: [],
    })

    await vista.get('button[aria-label="Editar Migración"]').trigger('click')
    await flushPromises()
    const form = formulario('Editar diagrama')
    const nombre = form.querySelector<HTMLInputElement>('#diagrama-editado-nombre')!
    expect(nombre.value).toBe('Migración')
    await escribir(nombre, 'Migración 2027')
    await escribir(form.querySelector('#diagrama-editado-descripcion')!, '')
    form.dispatchEvent(new Event('submit'))
    await flushPromises()

    expect(actualizarDiagrama).toHaveBeenCalledWith(1, {
      nombre: 'Migración 2027',
      descripcion: null,
    })
    expect(listarDiagramas).toHaveBeenCalledTimes(2)
  })

  it('eliminar pide confirmación, borra y recarga; un fallo se ve en el diálogo', async () => {
    const vista = await montar()
    vi.mocked(eliminarDiagrama)
      .mockRejectedValueOnce(new ErrorApi(404, 'Diagrama no encontrado'))
      .mockResolvedValueOnce(undefined)

    await vista.get('button[aria-label="Eliminar Migración"]').trigger('click')
    await flushPromises()
    expect(document.body.querySelector('[role="alertdialog"]')?.textContent).toContain(
      '¿Eliminar el diagrama Migración?',
    )
    botonDialogo('Eliminar').click()
    await flushPromises()
    expect(document.body.querySelector('[role="alertdialog"]')?.textContent).toContain(
      'Diagrama no encontrado',
    )

    botonDialogo('Eliminar').click()
    await flushPromises()
    expect(eliminarDiagrama).toHaveBeenCalledWith(1)
    expect(listarDiagramas).toHaveBeenCalledTimes(2)
  })
})
