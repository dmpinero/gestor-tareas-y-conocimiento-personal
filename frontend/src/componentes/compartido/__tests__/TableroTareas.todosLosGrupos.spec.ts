import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, ref } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import { clienteApi } from '@/api/cliente'
import type { GrupoEstados, Tarea } from '@/api/tipos'
import { useTiendaTareas } from '@/stores/tareas'
import TableroTareas from '../TableroTareas.vue'

// «Todos los grupos» en el selector del tablero: un carril horizontal por grupo
// de estados, plegable, con las columnas de su grupo.

vi.mock('@/api/cliente', () => ({
  clienteApi: {
    obtener: vi.fn<(...args: unknown[]) => unknown>(),
    crear: vi.fn<(...args: unknown[]) => unknown>(),
    actualizar: vi.fn<(...args: unknown[]) => unknown>(),
    parchear: vi.fn<(...args: unknown[]) => unknown>(),
    eliminar: vi.fn<(...args: unknown[]) => unknown>(),
  },
}))

const CLAVE_TODOS = 'gestor-tareas:tablero-todos-los-grupos'
const CLAVE_PLEGADOS = 'gestor-tareas:grupos-plegados-tablero'

const DESARROLLO: GrupoEstados = {
  id: 1,
  nombre: 'Desarrollo',
  tareas: 2,
  estados: [
    { id: 10, nombre: 'Pendiente', posicion: 1, tareas: 1 },
    { id: 11, nombre: 'En curso', posicion: 2, tareas: 1 },
  ],
}

const VENTAS: GrupoEstados = {
  id: 2,
  nombre: 'Ventas',
  tareas: 1,
  estados: [
    { id: 20, nombre: 'Nuevo', posicion: 1, tareas: 1 },
    { id: 21, nombre: 'Ganado', posicion: 2, tareas: 0 },
  ],
}

const GRUPOS = [DESARROLLO, VENTAS]

function tarea(id: number, nombre: string, grupo: GrupoEstados, idEstado: number): Tarea {
  const estado = grupo.estados.find((e) => e.id === idEstado)!
  return {
    id,
    nombre,
    prioridad: null,
    descripcion: '',
    fecha_creacion: '2026-11-10T09:00:00',
    fecha_vencimiento: null,
    etiquetas: [],
    asignados: [],
    tipo: null,
    oportunidad: null,
    completada: false,
    subtareas: [],
    grupo_estados: { id: grupo.id, nombre: grupo.nombre },
    estado: { id: estado.id, nombre: estado.nombre },
    workflow: null,
    vinculadas: [],
    subestado: null,
    congelada_en: null,
    hibernada_desde: null,
  }
}

const INFORME = tarea(1, 'Informe', DESARROLLO, 10)
const DESPLIEGUE = tarea(2, 'Despliegue', DESARROLLO, 11)
const PROPUESTA = tarea(3, 'Propuesta', VENTAS, 20)
const TAREAS = [INFORME, DESPLIEGUE, PROPUESTA]

let envoltorio: VueWrapper | null = null
let anadidas: [number, number][] = []

async function montar(idInicial: number | null = 1): Promise<VueWrapper> {
  envoltorio?.unmount()
  const pinia = createPinia()
  setActivePinia(pinia)
  const tienda = useTiendaTareas()
  tienda.tareas = structuredClone(TAREAS)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:ruta(.*)*', component: { render: () => null } }],
  })
  const contenedor = defineComponent({
    setup() {
      const idGrupo = ref<number | null>(idInicial)
      return () =>
        h(TableroTareas, {
          tareas: tienda.tareas,
          grupos: GRUPOS,
          idGrupo: idGrupo.value,
          'onUpdate:idGrupo': (id: number | null) => {
            idGrupo.value = id
          },
          onAnadirTarea: (idGrupoAlta: number, idEstado: number) => {
            anadidas.push([idGrupoAlta, idEstado])
          },
        })
    },
  })
  envoltorio = mount(contenedor, {
    attachTo: document.body,
    global: { plugins: [pinia, router] },
  })
  await flushPromises()
  return envoltorio
}

function selector(): HTMLSelectElement {
  return document.body.querySelector<HTMLSelectElement>('#tablero-grupo')!
}

async function elegir(valor: string): Promise<void> {
  selector().value = valor
  selector().dispatchEvent(new Event('change'))
  await flushPromises()
}

function carriles(): string[] {
  return [...document.body.querySelectorAll('section[data-carril-grupo]')].map(
    (carril) => carril.getAttribute('aria-label') ?? '',
  )
}

function carril(nombre: string): HTMLElement {
  const elemento = document.body.querySelector<HTMLElement>(
    `section[data-carril-grupo][aria-label="Grupo ${nombre}"]`,
  )
  if (!elemento) throw new Error(`No se encontró el carril "${nombre}"`)
  return elemento
}

function columnas(dentro: ParentNode = document.body): string[] {
  return [...dentro.querySelectorAll('section[aria-label^="Estado "]')].map(
    (columna) => columna.getAttribute('aria-label') ?? '',
  )
}

function columna(nombre: string): HTMLElement {
  return document.body.querySelector<HTMLElement>(`section[aria-label="Estado ${nombre}"]`)!
}

function nombresTarjetas(dentro: ParentNode = document.body): string[] {
  return [...dentro.querySelectorAll('[data-nombre-tarjeta]')].map(
    (boton) => boton.textContent?.trim() ?? '',
  )
}

function botonPlegar(nombre: string): HTMLButtonElement {
  return carril(nombre).querySelector<HTMLButtonElement>('button[data-plegar-grupo]')!
}

function tarjeta(nombre: string): HTMLElement {
  const boton = [...document.body.querySelectorAll('[data-nombre-tarjeta]')].find(
    (b) => b.textContent?.trim() === nombre,
  )
  return boton!.closest<HTMLElement>('[data-tarjeta]')!
}

function lanzarEventoArrastre(elemento: Element, tipo: string, dataTransfer: object): void {
  const evento = new Event(tipo, { bubbles: true, cancelable: true })
  Object.defineProperty(evento, 'dataTransfer', { value: dataTransfer })
  elemento.dispatchEvent(evento)
}

async function arrastrar(origen: Element, destino: Element): Promise<void> {
  const dataTransfer = { effectAllowed: '', dropEffect: '', setData: vi.fn<() => void>() }
  lanzarEventoArrastre(origen, 'dragstart', dataTransfer)
  lanzarEventoArrastre(destino, 'dragover', dataTransfer)
  await flushPromises()
  lanzarEventoArrastre(destino, 'drop', dataTransfer)
  lanzarEventoArrastre(origen, 'dragend', dataTransfer)
  await flushPromises()
}

beforeEach(() => {
  localStorage.clear()
  anadidas = []
  vi.mocked(clienteApi.parchear).mockReset()
})

afterEach(() => {
  envoltorio?.unmount()
  envoltorio = null
  document.body.innerHTML = ''
})

describe('TableroTareas con «Todos los grupos»', () => {
  it('el selector ofrece «Todos los grupos» detrás de los grupos', async () => {
    await montar()
    const opciones = [...selector().options].map((opcion) => opcion.textContent?.trim())
    expect(opciones).toEqual(['Desarrollo', 'Ventas', 'Todos los grupos'])
  })

  it('con un grupo elegido sigue mostrando solo ese grupo, sin carriles', async () => {
    await montar(2)
    expect(carriles()).toEqual([])
    expect(columnas()).toEqual(['Estado Nuevo', 'Estado Ganado'])
    expect(nombresTarjetas()).toEqual(['Propuesta'])
  })

  it('muestra un carril por grupo con sus columnas y sus tareas', async () => {
    await montar()
    await elegir('todos')

    expect(carriles()).toEqual(['Grupo Desarrollo', 'Grupo Ventas'])
    expect(columnas(carril('Desarrollo'))).toEqual(['Estado Pendiente', 'Estado En curso'])
    expect(columnas(carril('Ventas'))).toEqual(['Estado Nuevo', 'Estado Ganado'])
    expect(nombresTarjetas(carril('Desarrollo'))).toEqual(['Informe', 'Despliegue'])
    expect(nombresTarjetas(carril('Ventas'))).toEqual(['Propuesta'])
    expect(botonPlegar('Desarrollo').textContent).toContain('2')
    expect(botonPlegar('Ventas').textContent).toContain('1')
  })

  it('recuerda «Todos los grupos» en este navegador y vuelve a un grupo al elegirlo', async () => {
    await montar()
    await elegir('todos')
    expect(localStorage.getItem(CLAVE_TODOS)).toBe('true')

    await montar()
    expect(selector().value).toBe('todos')
    expect(carriles()).toHaveLength(2)

    await elegir('2')
    expect(localStorage.getItem(CLAVE_TODOS)).toBe('false')
    expect(carriles()).toEqual([])
    expect(nombresTarjetas()).toEqual(['Propuesta'])
  })

  it('pliega y despliega un carril y lo recuerda', async () => {
    await montar()
    await elegir('todos')

    expect(botonPlegar('Ventas').getAttribute('aria-expanded')).toBe('true')
    botonPlegar('Ventas').click()
    await flushPromises()
    expect(botonPlegar('Ventas').getAttribute('aria-expanded')).toBe('false')
    expect(columnas(carril('Ventas'))).toEqual([])
    expect(columnas(carril('Desarrollo'))).toHaveLength(2)
    expect(JSON.parse(localStorage.getItem(CLAVE_PLEGADOS)!)).toEqual([2])

    await montar()
    expect(columnas(carril('Ventas'))).toEqual([])

    botonPlegar('Ventas').click()
    await flushPromises()
    expect(columnas(carril('Ventas'))).toHaveLength(2)
    expect(JSON.parse(localStorage.getItem(CLAVE_PLEGADOS)!)).toEqual([])
  })

  it('«Añadir tarea» de una columna avisa con el grupo de su carril', async () => {
    await montar()
    await elegir('todos')
    columna('Ganado')
      .querySelector<HTMLButtonElement>('[aria-label="Añadir tarea en Ganado"]')!
      .click()
    columna('En curso')
      .querySelector<HTMLButtonElement>('[aria-label="Añadir tarea en En curso"]')!
      .click()
    expect(anadidas).toEqual([
      [2, 21],
      [1, 11],
    ])
  })

  it('«Mover a…» ofrece solo los estados del grupo de la tarea', async () => {
    await montar()
    await elegir('todos')
    document.body.querySelector<HTMLButtonElement>('#mover-tarea-3')!.click()
    await flushPromises()
    const menu = document.body.querySelector('[data-menu-mover]')!
    const destinos = [...menu.querySelectorAll('ul button')].map((b) => b.textContent?.trim())
    expect(destinos).toEqual(['Ganado'])
  })

  it('arrastrar dentro del carril cambia el estado; a otro grupo no hace nada', async () => {
    vi.mocked(clienteApi.parchear).mockImplementation(async (_ruta: unknown, cuerpo: unknown) => {
      const idEstado = (cuerpo as { estado_id: number }).estado_id
      const estado = VENTAS.estados.find((e) => e.id === idEstado)!
      return { ...structuredClone(PROPUESTA), estado: { id: estado.id, nombre: estado.nombre } }
    })
    await montar()
    await elegir('todos')

    await arrastrar(tarjeta('Propuesta'), columna('Pendiente'))
    expect(clienteApi.parchear).not.toHaveBeenCalled()
    expect(nombresTarjetas(columna('Nuevo'))).toEqual(['Propuesta'])

    await arrastrar(tarjeta('Propuesta'), columna('Ganado'))
    expect(clienteApi.parchear).toHaveBeenCalledWith('/tareas/3/estado', { estado_id: 21 })
    expect(nombresTarjetas(columna('Ganado'))).toEqual(['Propuesta'])
  })
})
