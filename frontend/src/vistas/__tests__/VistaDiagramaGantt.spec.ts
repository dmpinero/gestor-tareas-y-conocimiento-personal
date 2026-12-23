import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'

import { ErrorApi } from '@/api/cliente'
import { guardarContenidoDiagrama, obtenerDiagrama } from '@/api/gantt'
import type { ContenidoGantt, DiagramaGanttDetalle } from '@/api/tipos'
import { hacerSnapshot } from '@/lib/snapshot'
import VistaDiagramaGantt from '../VistaDiagramaGantt.vue'

vi.mock('@/lib/snapshot', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/lib/snapshot')>()),
  hacerSnapshot: vi.fn<(elemento: HTMLElement, nombre: string) => Promise<{ copiada: boolean }>>(),
}))

vi.mock('@/api/gantt', () => ({
  obtenerDiagrama: vi.fn<(id: number) => Promise<unknown>>(),
  guardarContenidoDiagrama: vi.fn<(id: number, contenido: unknown) => Promise<unknown>>(),
}))

const tema = vi.hoisted(() => ({ oscuro: false }))
vi.mock('@/composables/useModoOscuro', async () => {
  const { ref } = await import('vue')
  const temaActual = ref(tema.oscuro ? 'oscuro' : 'claro')
  return { useModoOscuro: () => ({ temaActual, alternar: vi.fn<() => void>() }) }
})

// El lienzo de SVAR se prueba aparte (LienzoGantt.spec.ts); aquí se sustituye
// por un doble que recibe las mismas props, emite `listo`/`cambio` a demanda y
// expone los mismos métodos.
const lienzo = vi.hoisted(() => ({
  montajes: 0,
  contenido: { tareas: [], enlaces: [] } as unknown,
  anadirTarea: vi.fn<() => void>(),
  acercar: vi.fn<() => void>(),
  alejar: vi.fn<() => void>(),
  restaurarCaptura: vi.fn<() => Promise<void>>(),
  ajustarParaCaptura: vi.fn<() => Promise<() => Promise<void>>>(),
}))
vi.mock('@/componentes/gantt/LienzoGantt.vue', async () => {
  const { defineComponent, h } = await import('vue')
  return {
    default: defineComponent({
      name: 'LienzoGantt',
      props: {
        tareas: { type: Array, required: true },
        enlaces: { type: Array, required: true },
        oscuro: { type: Boolean, required: true },
        colores: { type: Object, required: true },
        mostrarAvance: { type: Boolean, default: false },
        mostrarHoy: { type: Boolean, default: true },
        fechaHoy: { type: String, default: '' },
      },
      emits: ['listo', 'cambio'],
      setup(_, { expose }) {
        lienzo.montajes += 1
        expose({
          contenido: () => lienzo.contenido,
          anadirTarea: lienzo.anadirTarea,
          acercar: lienzo.acercar,
          alejar: lienzo.alejar,
          ajustarParaCaptura: lienzo.ajustarParaCaptura,
        })
        return () => h('div', { 'data-testid': 'lienzo-gantt' })
      },
    }),
  }
})

const DIAGRAMA: DiagramaGanttDetalle = {
  id: 7,
  nombre: 'Migración',
  descripcion: 'Paso a la nube',
  actualizado: '2026-12-04T10:00:00',
  colores: { tarea: '#3b82f6', subtarea: '#0ea5e9', resumen: '#059669', hito: '#9333ea' },
  tareas: [
    {
      id: 1,
      texto: 'Análisis',
      inicio: '2026-12-07',
      fin: '2026-12-08',
      progreso: 0,
      tipo: 'tarea',
      padre: null,
    },
  ],
  enlaces: [],
}

function contenidoCon(texto: string): ContenidoGantt {
  return {
    tareas: [
      {
        clave: '1',
        texto,
        inicio: '2026-12-07',
        fin: '2026-12-08',
        progreso: 0,
        tipo: 'tarea',
        padre: null,
      },
    ],
    enlaces: [],
  }
}

let contenedor: VueWrapper | undefined
let enrutador: Router

async function montar(): Promise<VueWrapper> {
  enrutador = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/gantt', component: { template: '<div />' } },
      { path: '/gantt/:id', component: VistaDiagramaGantt, props: true },
    ],
  })
  await enrutador.push('/gantt/7')
  contenedor = mount(
    { template: '<RouterView />' },
    { global: { plugins: [enrutador] }, attachTo: document.body },
  )
  await flushPromises()
  return contenedor
}

function doble(vista: VueWrapper): VueWrapper {
  return vista.findComponent({ name: 'LienzoGantt' }) as VueWrapper
}

async function emitir(vista: VueWrapper, evento: 'listo' | 'cambio', contenido: ContenidoGantt) {
  doble(vista).vm.$emit(evento, contenido)
  await flushPromises()
}

function botonGuardar(vista: VueWrapper) {
  return vista.get('button[data-testid="guardar-gantt"]')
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
  localStorage.clear()
  vi.clearAllMocks()
  lienzo.restaurarCaptura.mockResolvedValue(undefined)
  lienzo.ajustarParaCaptura.mockResolvedValue(lienzo.restaurarCaptura)
  lienzo.montajes = 0
  vi.mocked(obtenerDiagrama).mockResolvedValue(DIAGRAMA)
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('VistaDiagramaGantt', () => {
  it('carga el diagrama y pasa sus tareas y enlaces al lienzo con el tema actual', async () => {
    const vista = await montar()

    expect(obtenerDiagrama).toHaveBeenCalledWith(7)
    expect(vista.get('h2').text()).toBe('Migración')
    expect(vista.text()).toContain('Paso a la nube')
    expect(doble(vista).props()).toEqual({
      tareas: DIAGRAMA.tareas,
      enlaces: DIAGRAMA.enlaces,
      oscuro: false,
      colores: DIAGRAMA.colores,
      mostrarAvance: false,
      mostrarHoy: true,
      fechaHoy: '',
    })
    expect(vista.get('a[href="/gantt"]').text()).toContain('Gantt')
  })

  it('muestra el error de la API si el diagrama no existe', async () => {
    vi.mocked(obtenerDiagrama).mockRejectedValue(new ErrorApi(404, 'Diagrama no encontrado'))
    const vista = await montar()

    expect(vista.get('[role="alert"]').text()).toBe('Diagrama no encontrado')
    expect(vista.find('[data-testid="lienzo-gantt"]').exists()).toBe(false)
  })

  it('marca los cambios sin guardar según lo que emite el lienzo', async () => {
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))

    expect(vista.find('[data-testid="cambios-sin-guardar"]').exists()).toBe(false)
    expect(botonGuardar(vista).attributes('disabled')).toBeDefined()

    await emitir(vista, 'cambio', contenidoCon('Análisis funcional'))
    expect(vista.get('[data-testid="cambios-sin-guardar"]').text()).toBe('Cambios sin guardar')
    expect(botonGuardar(vista).attributes('disabled')).toBeUndefined()

    // Deshacer hasta el estado cargado deja de contar como cambio.
    await emitir(vista, 'cambio', contenidoCon('Análisis'))
    expect(vista.find('[data-testid="cambios-sin-guardar"]').exists()).toBe(false)
  })

  it('«Guardar» envía el contenido del lienzo y recarga el lienzo con la respuesta', async () => {
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    await emitir(vista, 'cambio', contenidoCon('Diseño'))
    lienzo.contenido = contenidoCon('Diseño')
    const guardado = {
      ...DIAGRAMA,
      tareas: [{ ...DIAGRAMA.tareas[0]!, id: 40, texto: 'Diseño' }],
    }
    vi.mocked(guardarContenidoDiagrama).mockResolvedValue(guardado)

    await botonGuardar(vista).trigger('click')
    await flushPromises()

    expect(guardarContenidoDiagrama).toHaveBeenCalledWith(7, {
      ...contenidoCon('Diseño'),
      colores: DIAGRAMA.colores,
    })
    expect(lienzo.montajes).toBe(2)
    expect((doble(vista).props() as { tareas: unknown }).tareas).toEqual(guardado.tareas)
    await emitir(vista, 'listo', contenidoCon('Diseño'))
    expect(vista.find('[data-testid="cambios-sin-guardar"]').exists()).toBe(false)
    expect(vista.text()).toContain('Cambios guardados.')
  })

  it('«Colores» cambia el color de cada tipo al momento, cuenta como cambio y se guarda', async () => {
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    expect(vista.find('[data-testid="panel-colores"]').exists()).toBe(false)

    const boton = vista.get('button[data-testid="boton-colores"]')
    await boton.trigger('click')
    expect(boton.attributes('aria-expanded')).toBe('true')
    const etiquetas = vista.findAll('[data-testid="panel-colores"] label').map((l) => l.text())
    expect(etiquetas).toEqual(['Tareas', 'Subtareas', 'Tareas resumen', 'Hitos'])

    await vista.get('input[aria-label="Color de los hitos"]').setValue('#ff0000')
    const nuevos = { ...DIAGRAMA.colores, hito: '#ff0000' }
    expect((doble(vista).props() as { colores: unknown }).colores).toEqual(nuevos)
    expect(vista.get('[data-testid="cambios-sin-guardar"]').text()).toBe('Cambios sin guardar')

    lienzo.contenido = contenidoCon('Análisis')
    vi.mocked(guardarContenidoDiagrama).mockResolvedValue({ ...DIAGRAMA, colores: nuevos })
    await botonGuardar(vista).trigger('click')
    await flushPromises()

    expect(guardarContenidoDiagrama).toHaveBeenCalledWith(7, {
      ...contenidoCon('Análisis'),
      colores: nuevos,
    })
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    expect(vista.find('[data-testid="cambios-sin-guardar"]').exists()).toBe(false)
  })

  it('«Ver» elige qué se ve (% de avance, línea de hoy y su fecha), sin contar como cambio, y se recuerda', async () => {
    let vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    const opciones = () => vista.findComponent({ name: 'OpcionesVistaGantt' })
    const lienzoProps = () =>
      doble(vista).props() as { mostrarAvance: boolean; mostrarHoy: boolean; fechaHoy: string }
    expect(vista.find('button[data-testid="boton-avance"]').exists()).toBe(false)
    expect(opciones().props()).toEqual({ avance: false, hoy: true, fechaHoy: '' })

    opciones().vm.$emit('update:avance', true)
    opciones().vm.$emit('update:hoy', false)
    opciones().vm.$emit('update:fechaHoy', '2027-01-15')
    await flushPromises()
    expect(lienzoProps()).toMatchObject({
      mostrarAvance: true,
      mostrarHoy: false,
      fechaHoy: '2027-01-15',
    })
    expect(vista.find('[data-testid="cambios-sin-guardar"]').exists()).toBe(false)

    // Al volver a abrir el diagrama se mantienen; la fecha es la de este diagrama.
    contenedor?.unmount()
    vista = await montar()
    expect(opciones().props()).toEqual({ avance: true, hoy: false, fechaHoy: '2027-01-15' })
    expect(localStorage.getItem('gestor-tareas:gantt-fecha-hoy:7')).toBe('2027-01-15')
  })

  it('«Snapshot» captura el diagrama sin los botones y avisa de que se descargó y copió', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date(2026, 11, 23, 9, 5))
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    // Al capturar: el proyecto entero (zoom ajustado) y con el % de avance,
    // aunque esté desactivado.
    let enLaCaptura: { ajustado: boolean; avance: boolean } | null = null
    vi.mocked(hacerSnapshot).mockImplementation(async () => {
      enLaCaptura = {
        ajustado: lienzo.ajustarParaCaptura.mock.calls.length === 1,
        avance: (doble(vista).props() as { mostrarAvance: boolean }).mostrarAvance,
      }
      return { copiada: true }
    })
    expect((doble(vista).props() as { mostrarAvance: boolean }).mostrarAvance).toBe(false)

    await vista.get('button[data-testid="boton-snapshot"]').trigger('click')
    await flushPromises()

    expect(enLaCaptura).toEqual({ ajustado: true, avance: true })
    // Después, el zoom y la etiqueta vuelven a como estaban.
    expect(lienzo.restaurarCaptura).toHaveBeenCalledTimes(1)
    expect((doble(vista).props() as { mostrarAvance: boolean }).mostrarAvance).toBe(false)
    expect(localStorage.getItem('gestor-tareas:gantt-mostrar-avance')).toBeNull()

    const [elemento, nombre] = vi.mocked(hacerSnapshot).mock.calls[0]!
    expect(elemento.querySelector('h2')?.textContent).toBe('Migración')
    expect(elemento.querySelector('[data-testid="lienzo-gantt"]')).not.toBeNull()
    expect(nombre).toBe('Migracion-2026-12-23-0905.png')
    // Los controles de la cabecera (botones y avisos) quedan fuera de la captura.
    const controles = vista
      .get('button[data-testid="guardar-gantt"]')
      .element.closest('[data-sin-snapshot]')
    expect(controles).not.toBeNull()
    expect(controles!.contains(vista.get('button[data-testid="boton-snapshot"]').element)).toBe(
      true,
    )
    expect(vista.get('[data-testid="aviso-snapshot"]').text()).toBe(
      'Captura descargada y copiada al portapapeles.',
    )
    vi.useRealTimers()
  })

  it('«Snapshot» sin portapapeles solo avisa de la descarga, y muestra el error si falla', async () => {
    vi.mocked(hacerSnapshot).mockResolvedValueOnce({ copiada: false })
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    const boton = vista.get('button[data-testid="boton-snapshot"]')

    await boton.trigger('click')
    await flushPromises()
    expect(vista.get('[data-testid="aviso-snapshot"]').text()).toBe('Captura descargada.')

    vi.mocked(hacerSnapshot).mockRejectedValueOnce(new Error('No se pudo generar la captura.'))
    await boton.trigger('click')
    await flushPromises()
    expect(vista.get('[role="alert"]').text()).toBe('No se pudo generar la captura.')
    // Aunque falle, el zoom se restaura.
    expect(lienzo.restaurarCaptura).toHaveBeenCalledTimes(2)
  })

  it('«Restablecer colores» vuelve a los de por defecto', async () => {
    vi.mocked(obtenerDiagrama).mockResolvedValue({
      ...DIAGRAMA,
      colores: { tarea: '#000000', subtarea: '#000000', resumen: '#000000', hito: '#000000' },
    })
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))

    await vista.get('button[data-testid="boton-colores"]').trigger('click')
    await vista.get('button[data-testid="restablecer-colores"]').trigger('click')

    expect((doble(vista).props() as { colores: unknown }).colores).toEqual(DIAGRAMA.colores)
    expect(vista.get('[data-testid="cambios-sin-guardar"]').text()).toBe('Cambios sin guardar')
  })

  it('muestra el error de la API al guardar y mantiene los cambios', async () => {
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    await emitir(vista, 'cambio', contenidoCon('Diseño'))
    lienzo.contenido = contenidoCon('Diseño')
    vi.mocked(guardarContenidoDiagrama).mockRejectedValue(
      new ErrorApi(422, 'Las tareas no pueden ser padres de sí mismas ni formar ciclos.'),
    )

    await botonGuardar(vista).trigger('click')
    await flushPromises()

    expect(vista.get('[role="alert"]').text()).toBe(
      'Las tareas no pueden ser padres de sí mismas ni formar ciclos.',
    )
    expect(lienzo.montajes).toBe(1)
    expect(vista.find('[data-testid="cambios-sin-guardar"]').exists()).toBe(true)
  })

  it('no envía tareas sin nombre', async () => {
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    await emitir(vista, 'cambio', contenidoCon(''))
    lienzo.contenido = contenidoCon('')

    await botonGuardar(vista).trigger('click')
    await flushPromises()

    expect(guardarContenidoDiagrama).not.toHaveBeenCalled()
    expect(vista.get('[role="alert"]').text()).toBe('Todas las tareas tienen que tener nombre.')
  })

  it('un diagrama vacío ofrece añadir la primera tarea', async () => {
    vi.mocked(obtenerDiagrama).mockResolvedValue({ ...DIAGRAMA, tareas: [] })
    const vista = await montar()
    await emitir(vista, 'listo', { tareas: [], enlaces: [] })

    expect(vista.text()).toContain('Este diagrama todavía no tiene tareas.')
    await vista.get('button[data-testid="primera-tarea"]').trigger('click')
    expect(lienzo.anadirTarea).toHaveBeenCalledOnce()

    await emitir(vista, 'cambio', contenidoCon('Nueva tarea'))
    expect(vista.text()).not.toContain('Este diagrama todavía no tiene tareas.')
  })

  it('los botones de zoom llaman al lienzo', async () => {
    const vista = await montar()

    await vista.get('button[aria-label="Acercar"]').trigger('click')
    await vista.get('button[aria-label="Alejar"]').trigger('click')

    expect(lienzo.acercar).toHaveBeenCalledOnce()
    expect(lienzo.alejar).toHaveBeenCalledOnce()
  })

  it('salir con cambios pide confirmar el descarte; «Seguir editando» se queda', async () => {
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    await emitir(vista, 'cambio', contenidoCon('Diseño'))

    await enrutador.push('/gantt')
    await flushPromises()
    expect(enrutador.currentRoute.value.path).toBe('/gantt/7')
    expect(document.body.querySelector('[role="alertdialog"]')?.textContent).toContain(
      '¿Descartar los cambios?',
    )

    botonDialogo('Seguir editando').click()
    await flushPromises()
    expect(enrutador.currentRoute.value.path).toBe('/gantt/7')

    await enrutador.push('/gantt')
    await flushPromises()
    botonDialogo('Descartar').click()
    await flushPromises()
    expect(enrutador.currentRoute.value.path).toBe('/gantt')
    void vista
  })

  it('sin cambios sale sin preguntar', async () => {
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))

    await enrutador.push('/gantt')
    await flushPromises()

    expect(enrutador.currentRoute.value.path).toBe('/gantt')
    expect(document.body.querySelector('[role="alertdialog"]')).toBeNull()
    void vista
  })

  it('cerrar la pestaña con cambios pide confirmación al navegador', async () => {
    const vista = await montar()
    await emitir(vista, 'listo', contenidoCon('Análisis'))
    const sinCambios = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(sinCambios)
    expect(sinCambios.defaultPrevented).toBe(false)

    await emitir(vista, 'cambio', contenidoCon('Diseño'))
    const conCambios = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(conCambios)
    expect(conCambios.defaultPrevented).toBe(true)
  })
})
