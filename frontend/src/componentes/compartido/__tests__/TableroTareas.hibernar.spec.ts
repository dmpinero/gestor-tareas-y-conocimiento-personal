import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent, h, ref } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'

import { clienteApi } from '@/api/cliente'
import type { GrupoEstados, Subtarea, Tarea } from '@/api/tipos'
import { useTiendaTareas } from '@/stores/tareas'
import TableroTareas from '../TableroTareas.vue'

vi.mock('@/api/cliente', () => ({
  clienteApi: {
    obtener: vi.fn<(...args: unknown[]) => unknown>(),
    crear: vi.fn<(...args: unknown[]) => unknown>(),
    actualizar: vi.fn<(...args: unknown[]) => unknown>(),
    parchear: vi.fn<(...args: unknown[]) => unknown>(),
    eliminar: vi.fn<(...args: unknown[]) => unknown>(),
  },
}))

const GRUPO: GrupoEstados = {
  id: 1,
  nombre: 'Desarrollo',
  tareas: 2,
  estados: [{ id: 10, nombre: 'Pendiente', posicion: 1, tareas: 2 }],
}

// Instante en UTC, como lo da la API ("YYYY-MM-DDTHH:MM:SSZ"), de una hora local.
function instanteUtc(fechaLocal: Date): string {
  return fechaLocal.toISOString().replace(/\.\d{3}Z$/, 'Z')
}

function tarea(id: number, nombre: string, hibernadaDesde: string | null): Tarea {
  return {
    id,
    nombre,
    prioridad: null,
    descripcion: '',
    fecha_creacion: '2026-11-10T09:00:00',
    // Vence en 1 h: sin congelar muestra la campana urgente.
    fecha_vencimiento: '2026-11-20T18:00:00',
    etiquetas: [],
    asignados: [],
    tipo: null,
    oportunidad: null,
    completada: false,
    subtareas: [],
    grupo_estados: { id: 1, nombre: 'Desarrollo' },
    estado: { id: 10, nombre: 'Pendiente' },
    workflow: null,
    vinculadas: [],
    subestado: null,
    congelada_en: null,
    hibernada_desde: hibernadaDesde,
  }
}

const HIBERNADA = tarea(1, 'Hibernada', instanteUtc(new Date(2026, 10, 20, 16, 0, 0)))
const NORMAL = tarea(2, 'Normal', null)

let envoltorio: VueWrapper | null = null

async function montar(tareas: Tarea[] = [HIBERNADA, NORMAL]): Promise<void> {
  const pinia = createPinia()
  setActivePinia(pinia)
  const tienda = useTiendaTareas()
  tienda.tareas = structuredClone(tareas)
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/:ruta(.*)*', component: { render: () => null } }],
  })
  const contenedor = defineComponent({
    setup() {
      const idGrupo = ref<number | null>(1)
      return () =>
        h(TableroTareas, {
          tareas: tienda.tareas,
          grupos: [GRUPO],
          personasResaltadas: [],
          idGrupo: idGrupo.value,
          'onUpdate:idGrupo': (id: number | null) => {
            idGrupo.value = id
          },
        })
    },
  })
  envoltorio = mount(contenedor, { attachTo: document.body, global: { plugins: [pinia, router] } })
  await flushPromises()
}

function tarjeta(nombre: string): Element {
  const encontrada = [...document.body.querySelectorAll('[data-tarjeta]')].find((t) =>
    t.querySelector('[data-nombre-tarjeta]')?.textContent?.includes(nombre),
  )
  if (!encontrada) throw new Error(`No hay tarjeta «${nombre}»`)
  return encontrada
}

describe('TableroTareas: tareas hibernadas', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date(2026, 10, 20, 17, 0, 0))
  })

  afterEach(() => {
    vi.useRealTimers()
    envoltorio?.unmount()
    envoltorio = null
    document.body.innerHTML = ''
  })

  it('la tarjeta de una tarea hibernada muestra "Hibernada", sin campanas y con el contador detenido', async () => {
    await montar()

    const hibernada = tarjeta('Hibernada')
    expect(hibernada.querySelector('[data-insignia-hibernada]')?.textContent?.trim()).toBe(
      'Hibernada',
    )
    expect(hibernada.querySelector('[data-aviso-vencimiento]')).toBeNull()
    const contador = hibernada.querySelector('[data-testid="contador-vencimiento"]')!
    expect(contador.getAttribute('data-congelado')).toBe('true')
    expect(contador.querySelector('[data-testid="contador-texto"]')?.textContent).toBe(
      'Vence en 02 h 00 min 00 s',
    )
  })

  it('la tarjeta de una tarea normal sigue igual: sin insignia, con campana y el contador en marcha', async () => {
    await montar()

    const normal = tarjeta('Normal')
    expect(normal.querySelector('[data-insignia-hibernada]')).toBeNull()
    expect(normal.querySelector('[data-aviso-vencimiento]')).not.toBeNull()
    const contador = normal.querySelector('[data-testid="contador-vencimiento"]')!
    expect(contador.getAttribute('data-congelado')).toBeNull()
    expect(contador.querySelector('[data-testid="contador-texto"]')?.textContent).toBe(
      'Vence en 01 h 00 min 00 s',
    )
    vi.advanceTimersByTime(1000)
    await flushPromises()
    expect(contador.querySelector('[data-testid="contador-texto"]')?.textContent).toBe(
      'Vence en 00 h 59 min 59 s',
    )
  })

  it('"Hibernar" en la tarjeta abre el diálogo e hiberna la tarea con su comentario opcional', async () => {
    vi.mocked(clienteApi.crear).mockResolvedValueOnce({
      ...NORMAL,
      hibernada_desde: instanteUtc(new Date(2026, 10, 20, 17, 0, 0)),
    })
    await montar()

    const boton = tarjeta('Normal').querySelector<HTMLButtonElement>(
      'button[aria-label="Hibernar la tarea Normal"]',
    )!
    boton.click()
    await flushPromises()
    const dialogo = document.body.querySelector<HTMLElement>('[role="alertdialog"]')!
    expect(dialogo.textContent).toContain('Hibernar la tarea Normal')
    ;[...dialogo.querySelectorAll<HTMLButtonElement>('button')]
      .find((b) => b.textContent?.trim() === 'Hibernar')!
      .click()
    await flushPromises()

    expect(clienteApi.crear).toHaveBeenCalledWith('/tareas/2/hibernar', { comentario: null })
    expect(document.body.querySelector('[role="alertdialog"]')).toBeNull()
    expect(tarjeta('Normal').querySelector('[data-insignia-hibernada]')).not.toBeNull()
  })

  it('"Reanudar" en la tarjeta de una tarea hibernada la reanuda sin diálogo', async () => {
    vi.mocked(clienteApi.crear).mockResolvedValueOnce({ ...HIBERNADA, hibernada_desde: null })
    await montar()

    tarjeta('Hibernada')
      .querySelector<HTMLButtonElement>('button[aria-label="Reanudar la tarea Hibernada"]')!
      .click()
    await flushPromises()

    expect(document.body.querySelector('[role="alertdialog"]')).toBeNull()
    expect(clienteApi.crear).toHaveBeenCalledWith('/tareas/1/reanudar', null)
    expect(tarjeta('Hibernada').querySelector('[data-insignia-hibernada]')).toBeNull()
  })
})

describe('TableroTareas: vencimiento de las subtareas', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date(2026, 10, 20, 17, 0, 0))
  })

  afterEach(() => {
    vi.useRealTimers()
    envoltorio?.unmount()
    envoltorio = null
    document.body.innerHTML = ''
  })

  function subtarea(id: number, nombre: string, cambios: Partial<Subtarea> = {}): Subtarea {
    return {
      id,
      nombre,
      asignado: null,
      prioridad: null,
      resuelta: false,
      comentarios: 0,
      // Vence en 3 h.
      fecha_vencimiento: '2026-11-20T20:00:00',
      ...cambios,
    }
  }

  const SUBTAREAS: Subtarea[] = [
    subtarea(31, 'Con fecha'),
    subtarea(32, 'Sin fecha', { fecha_vencimiento: null }),
    subtarea(33, 'Resuelta', { resuelta: true }),
  ]

  // Despliega las subtareas de la tarjeta y devuelve su panel (va justo
  // debajo de la tarjeta, no dentro).
  async function desplegar(nombre: string): Promise<Element> {
    const boton = tarjeta(nombre).querySelector<HTMLButtonElement>(
      `button[aria-label="3 subtareas de ${nombre}"]`,
    )!
    boton.click()
    await flushPromises()
    return document.getElementById(boton.getAttribute('aria-controls')!)!
  }

  function tarjetaSubtarea(contenedor: Element, nombre: string): Element {
    const encontrada = [...contenedor.querySelectorAll('[data-subtarea]')].find((s) =>
      s.querySelector('[data-nombre-subtarea]')?.textContent?.includes(nombre),
    )
    if (!encontrada) throw new Error(`No hay subtarea «${nombre}»`)
    return encontrada
  }

  it('la tarjeta de subtarea muestra la fecha corta y la cuenta atrás en marcha', async () => {
    await montar([{ ...NORMAL, subtareas: SUBTAREAS }])

    const conFecha = tarjetaSubtarea(await desplegar('Normal'), 'Con fecha')
    expect(
      conFecha.querySelector('[data-testid="vencimiento-corto"] time')?.getAttribute('datetime'),
    ).toBe('2026-11-20T20:00:00')
    const contador = conFecha.querySelector('[data-testid="contador-vencimiento"]')!
    expect(contador.getAttribute('data-congelado')).toBeNull()
    expect(contador.querySelector('[data-testid="contador-texto"]')?.textContent).toBe(
      'Vence en 03 h 00 min 00 s',
    )
  })

  it('sin fecha no muestra vencimiento y resuelta muestra solo la fecha con ✓', async () => {
    await montar([{ ...NORMAL, subtareas: SUBTAREAS }])
    const tarjetaTarea = await desplegar('Normal')

    const sinFecha = tarjetaSubtarea(tarjetaTarea, 'Sin fecha')
    expect(sinFecha.querySelector('[data-testid="vencimiento-corto"]')).toBeNull()
    const resuelta = tarjetaSubtarea(tarjetaTarea, 'Resuelta')
    expect(
      resuelta.querySelector('[data-testid="vencimiento-corto"]')?.getAttribute('data-icono'),
    ).toBe('completada')
    expect(resuelta.querySelector('[data-testid="contador-vencimiento"]')).toBeNull()
  })

  it('en una tarea hibernada la cuenta atrás de la subtarea queda detenida', async () => {
    await montar([{ ...HIBERNADA, subtareas: SUBTAREAS }])

    const conFecha = tarjetaSubtarea(await desplegar('Hibernada'), 'Con fecha')
    const contador = conFecha.querySelector('[data-testid="contador-vencimiento"]')!
    expect(contador.getAttribute('data-congelado')).toBe('true')
    // Hibernada desde las 16:00: quedaban 4 h.
    expect(contador.querySelector('[data-testid="contador-texto"]')?.textContent).toBe(
      'Vence en 04 h 00 min 00 s',
    )
  })
})
