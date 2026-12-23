import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { ColoresGantt, ContenidoGantt, EnlaceGantt, TareaGantt } from '@/api/tipos'
import { fechaATexto } from '@/lib/gantt'
import LienzoGantt from '../LienzoGantt.vue'
import PlantillaBarraGantt from '../PlantillaBarraGantt.vue'

// SVAR no se dibuja en jsdom: se sustituye por dobles que reproducen su
// contrato (`init(api)`, `api.on`, `api.exec`, `api.serialize`) y guardan lo
// que reciben, para probar la costura entre el componente y la librería.
const svar = vi.hoisted(() => {
  type Tarea = Record<string, unknown>
  const estado = {
    montajes: 0,
    props: {} as Record<string, unknown>,
    tareas: [] as Tarea[],
    enlaces: [] as Tarea[],
    manejadores: new Map<string, ((ev: unknown) => void)[]>(),
    ejecutadas: [] as [string, unknown][],
    editorItems: [] as { key: string; config?: { format?: string } }[],
    textoToolbar: '',
    /** Los atributos vivos del Gantt (para ver cómo cambian tras montarlo). */
    attrs: {} as Record<string, unknown>,
    /** Estado de la vista de SVAR (zoom y desplazamiento) y ancho del cronograma. */
    vista: { cellWidth: 44, zoom: { level: 3 }, scrollLeft: 120 },
    anchoContenido: 3000,
    pasosAlejar: 0,
    restauraciones: [] as unknown[],
  }
  const api = {
    on(accion: string, cb: (ev: unknown) => void) {
      estado.manejadores.set(accion, [...(estado.manejadores.get(accion) ?? []), cb])
    },
    exec(accion: string, params: unknown) {
      estado.ejecutadas.push([accion, params])
      const p = params as { dir?: number; ratio?: number; left?: number }
      if (accion === 'zoom-scale' && p.ratio !== undefined) {
        estado.vista.cellWidth = Math.round(estado.vista.cellWidth * (1 + (p.dir ?? 1) * p.ratio))
      } else if (accion === 'zoom-scale') {
        // Alejar: baja un nivel y el cronograma ocupa 1000 px menos, salvo en el
        // primer paso (al cambiar de escala las celdas se agrandan y el ancho no
        // baja); acercar, al revés.
        const alejar = (p.dir ?? 0) < 0
        estado.vista.zoom.level += p.dir ?? 0
        estado.vista.cellWidth = 30
        if (alejar && estado.pasosAlejar++ === 0) return Promise.resolve()
        estado.anchoContenido -= alejar ? 1000 : -1000
      }
      if (accion === 'scroll-chart') estado.vista.scrollLeft = p.left ?? 0
      return Promise.resolve()
    },
    getState() {
      // El proyecto (del 1 al 31 de diciembre) empieza en x = 300 y ocupa
      // `anchoContenido` px; un hito sin fin no sirve para medir.
      return {
        ...estado.vista,
        _tasks: [
          { $x: 280, $w: 20, start: new Date(2026, 11, 1) },
          {
            $x: 300,
            $w: estado.anchoContenido,
            start: new Date(2026, 11, 1),
            end: new Date(2026, 11, 31),
          },
        ],
      }
    },
    getStores() {
      return {
        data: {
          // Restaurar la escala: vuelve el ancho del cronograma de esa escala.
          setState(cambios: Partial<typeof estado.vista>) {
            estado.vista = { ...estado.vista, ...cambios }
            estado.restauraciones.push(cambios)
            estado.anchoContenido = 3000
          },
        },
      }
    },
    serialize(config?: { data?: string }) {
      return config?.data === 'links' ? estado.enlaces : estado.tareas
    },
  }
  /** Lanza una acción como si la hubiera hecho el usuario en el diagrama. */
  function disparar(accion: string, ev: unknown = {}): void {
    for (const cb of estado.manejadores.get(accion) ?? []) cb(ev)
  }
  return { estado, api, disparar }
})

vi.mock('@svar-ui/vue-gantt', async () => {
  const { defineComponent: dc, h: hh, inject: inj, onMounted: om } = await import('vue')
  const conSlot = (nombre: string, clase?: string) =>
    dc({
      name: nombre,
      inheritAttrs: false,
      setup(_, { slots, attrs }) {
        return () =>
          hh(
            'div',
            { class: clase, 'data-svar': nombre, 'data-fonts': String(attrs.fonts) },
            slots.default?.(),
          )
      },
    })
  return {
    Willow: conSlot('Willow', 'wx-willow-theme'),
    WillowDark: conSlot('WillowDark', 'wx-willow-dark-theme'),
    ContextMenu: conSlot('ContextMenu'),
    Toolbar: dc({
      name: 'Toolbar',
      props: { api: { type: Object, default: null } },
      setup() {
        const locale = inj<{ getGroup: (g: string) => (k: string) => string }>('wx-i18n')
        svar.estado.textoToolbar = locale?.getGroup('gantt')('New task') ?? ''
        return () => hh('div', { 'data-svar': 'Toolbar' })
      },
    }),
    Editor: dc({
      name: 'Editor',
      props: { api: { type: Object, default: null }, items: { type: Array, default: () => [] } },
      setup(props) {
        svar.estado.editorItems = props.items as { key: string }[]
        return () => hh('div', { 'data-svar': 'Editor' })
      },
    }),
    Gantt: dc({
      name: 'Gantt',
      inheritAttrs: false,
      setup(_, { attrs }) {
        svar.estado.montajes += 1
        svar.estado.props = { ...attrs }
        svar.estado.attrs = attrs
        svar.estado.tareas = [...(attrs.tasks as Record<string, unknown>[])]
        svar.estado.enlaces = [...(attrs.links as Record<string, unknown>[])]
        svar.estado.manejadores = new Map()
        om(() => (attrs.init as (api: unknown) => void)(svar.api))
        return () =>
          hh('div', { 'data-svar': 'Gantt' }, [
            hh(
              'div',
              {
                class: 'wx-chart',
                onVnodeMounted: (vnodo: { el: unknown }) => {
                  Object.defineProperty(vnodo.el as HTMLElement, 'clientWidth', {
                    get: () => 1000,
                  })
                },
              },
              [hh('div', { class: 'wx-scale' }), hh('div', { class: 'wx-area' })],
            ),
          ])
      },
    }),
    getEditorItems: () =>
      ['text', 'details', 'type', 'start', 'end', 'duration', 'progress', 'links'].map((key) => ({
        key,
        comp: key === 'start' || key === 'end' ? 'date' : 'text',
        config: key === 'start' || key === 'end' ? { format: '%d-%m-%Y' } : {},
      })),
    getDefaultColumns: () => [{ id: 'text' }, { id: 'start' }, { id: 'duration' }],
  }
})

const TAREAS: TareaGantt[] = [
  {
    id: 1,
    texto: 'Análisis',
    inicio: '2026-12-07',
    fin: '2026-12-08',
    progreso: 50,
    tipo: 'tarea',
    padre: null,
  },
  {
    id: 2,
    texto: 'Entrega',
    inicio: '2026-12-10',
    fin: '2026-12-10',
    progreso: 0,
    tipo: 'hito',
    padre: null,
  },
]
const ENLACES: EnlaceGantt[] = [{ id: 5, origen: 1, destino: 2, tipo: 'fin_inicio' }]

let contenedor: VueWrapper | undefined

const COLORES: ColoresGantt = {
  tarea: '#111111',
  subtarea: '#222222',
  resumen: '#333333',
  hito: '#444444',
}

function montar(oscuro = false, mostrarAvance = false): VueWrapper {
  contenedor = mount(LienzoGantt, {
    props: { tareas: TAREAS, enlaces: ENLACES, oscuro, colores: COLORES, mostrarAvance },
  })
  return contenedor
}

beforeEach(() => {
  svar.estado.montajes = 0
  svar.estado.vista = { cellWidth: 44, zoom: { level: 3 }, scrollLeft: 120 }
  svar.estado.anchoContenido = 3000
  svar.estado.pasosAlejar = 0
  svar.estado.restauraciones = []
  svar.estado.ejecutadas = []
})

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
})

describe('LienzoGantt', () => {
  it('pasa a SVAR las tareas y enlaces convertidos y su configuración', async () => {
    montar()
    await flushPromises()

    const props = svar.estado.props
    const tareas = props.tasks as { id: number; type: string; end: Date }[]
    expect(tareas.map((t) => [t.id, t.type])).toEqual([
      [1, 'task'],
      [2, 'milestone'],
    ])
    expect(fechaATexto(tareas[0]!.end)).toBe('2026-12-09')
    expect(props.links).toEqual([{ id: 5, source: 1, target: 2, type: 'e2s' }])
    expect(props.zoom).toBe(true)
    expect(props.undo).toBe(true)
    expect(props['inclusive-end'] ?? props.inclusiveEnd).toBe(true)
    const resaltar = (props['highlight-time'] ?? props.highlightTime) as (
      d: Date,
      u: string,
    ) => string
    expect(resaltar(new Date(2026, 11, 5), 'day')).toBe('wx-weekend')
  })

  it('con «% avance» activo, SVAR dibuja las barras con la plantilla del avance', async () => {
    montar(false, true)
    await flushPromises()

    const plantilla = svar.estado.props['task-template'] ?? svar.estado.props.taskTemplate
    expect(plantilla).toBe(PlantillaBarraGantt)
  })

  it('sin «% avance», SVAR dibuja las barras con su contenido por defecto', async () => {
    montar()
    await flushPromises()

    const plantilla = svar.estado.props['task-template'] ?? svar.estado.props.taskTemplate
    expect(plantilla).toBeUndefined()
  })

  it('para la captura aleja el zoom hasta que entra todo el proyecto, desde su inicio, y después lo deja como estaba', async () => {
    const vista = montar()
    await flushPromises()
    const lienzo = vista.vm as unknown as { ajustarParaCaptura: () => Promise<() => Promise<void>> }

    const restaurar = await lienzo.ajustarParaCaptura()

    const zooms = svar.estado.ejecutadas.filter(([accion]) => accion === 'zoom-scale')
    // El primer paso no reduce el ancho (cambio de escala): sigue alejando
    // hasta que el proyecto cabe con sus márgenes.
    expect(zooms).toHaveLength(4)
    // Cabe el tramo del proyecto (más el hueco para las etiquetas de la derecha)…
    expect(svar.estado.anchoContenido).toBeLessThanOrEqual(1000 - 240)
    // …y el cronograma empieza un poco antes de la primera barra.
    expect(svar.estado.vista.scrollLeft).toBe(240)
    expect(vista.emitted('cambio')).toBeUndefined()

    await restaurar()

    // Se restaura de una vez (sin deshacer los pasos de zoom), y exacto.
    expect(svar.estado.restauraciones).toHaveLength(1)
    expect(svar.estado.ejecutadas.filter(([accion]) => accion === 'zoom-scale')).toHaveLength(4)
    expect(svar.estado.vista.zoom.level).toBe(3)
    expect(svar.estado.vista.cellWidth).toBe(44)
    expect(svar.estado.vista.scrollLeft).toBe(120)
  })

  it('si el proyecto ya entra, la captura no cambia el zoom', async () => {
    svar.estado.anchoContenido = 500
    const vista = montar()
    await flushPromises()
    const lienzo = vista.vm as unknown as { ajustarParaCaptura: () => Promise<() => Promise<void>> }

    const restaurar = await lienzo.ajustarParaCaptura()
    await restaurar()

    expect(svar.estado.ejecutadas.filter(([accion]) => accion === 'zoom-scale')).toHaveLength(0)
    expect(svar.estado.vista).toEqual({ cellWidth: 44, zoom: { level: 3 }, scrollLeft: 120 })
  })

  // Línea «Hoy»: con 3000 px para los 30 días de diciembre (100 px por día),
  // el 23 a mediodía cae en 300 + 22,5 × 100 = 2550 px.
  function lineaHoy(): HTMLElement | null {
    return document.querySelector('.wx-area .linea-hoy')
  }

  it('dibuja una línea «Hoy» en el cronograma, a mediodía de hoy', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date(2026, 11, 23, 9, 30))
    contenedor = mount(LienzoGantt, {
      props: { tareas: TAREAS, enlaces: ENLACES, oscuro: false, colores: COLORES },
      attachTo: document.body,
    })
    await flushPromises()
    await vi.waitFor(() => expect(lineaHoy()).not.toBeNull())

    expect(lineaHoy()!.style.left).toBe('2550px')
    expect(lineaHoy()!.getAttribute('aria-hidden')).toBe('true')
    // La etiqueta va en la cabecera de fechas, sobre la línea.
    const etiqueta = document.querySelector<HTMLElement>('.wx-scale .etiqueta-hoy')
    expect(etiqueta?.textContent).toBe('Hoy')
    expect(etiqueta?.style.left).toBe('2550px')
    expect(etiqueta?.getAttribute('aria-hidden')).toBe('true')
    vi.useRealTimers()
  })

  it('si el diagrama sigue abierto al cambiar el día, la línea «Hoy» se mueve sola', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date(2026, 11, 23, 23, 59))
    contenedor = mount(LienzoGantt, {
      props: { tareas: TAREAS, enlaces: ENLACES, oscuro: false, colores: COLORES },
      attachTo: document.body,
    })
    await flushPromises()
    await vi.waitFor(() => expect(lineaHoy()).not.toBeNull())

    await vi.advanceTimersByTimeAsync(2 * 60_000)
    await vi.waitFor(() => expect(lineaHoy()!.style.left).toBe('2650px'))

    contenedor.unmount()
    contenedor = undefined
    expect(vi.getTimerCount()).toBe(0)
    vi.useRealTimers()
  })

  it('con otra fecha (pasada o futura) la línea va a ese día y su etiqueta muestra la fecha', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date(2026, 11, 23, 9, 30))
    contenedor = mount(LienzoGantt, {
      props: {
        tareas: TAREAS,
        enlaces: ENLACES,
        oscuro: false,
        colores: COLORES,
        fechaHoy: '2026-12-10',
      },
      attachTo: document.body,
    })
    await flushPromises()
    await vi.waitFor(() => expect(lineaHoy()).not.toBeNull())

    // El 10 a mediodía: 300 + 9,5 × 100.
    expect(lineaHoy()!.style.left).toBe('1250px')
    expect(document.querySelector('.etiqueta-hoy')!.textContent).toBe('10/12/2026')

    // Con la fecha de hoy vuelve a decir «Hoy»; vacía, también es hoy.
    await contenedor.setProps({ fechaHoy: '2026-12-23' })
    await vi.waitFor(() => expect(lineaHoy()!.style.left).toBe('2550px'))
    expect(document.querySelector('.etiqueta-hoy')!.textContent).toBe('Hoy')
    await contenedor.setProps({ fechaHoy: '' })
    await vi.waitFor(() => expect(document.querySelector('.etiqueta-hoy')!.textContent).toBe('Hoy'))
    vi.useRealTimers()
  })

  it('la línea se puede ocultar y volver a mostrar', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date(2026, 11, 23, 9, 30))
    contenedor = mount(LienzoGantt, {
      props: {
        tareas: TAREAS,
        enlaces: ENLACES,
        oscuro: false,
        colores: COLORES,
        mostrarHoy: false,
      },
      attachTo: document.body,
    })
    await flushPromises()
    await new Promise((resolver) => setTimeout(resolver, 100))
    expect(lineaHoy()).toBeNull()

    await contenedor.setProps({ mostrarHoy: true })
    await vi.waitFor(() => expect(lineaHoy()).not.toBeNull())
    await contenedor.setProps({ mostrarHoy: false })
    await vi.waitFor(() => expect(lineaHoy()).toBeNull())
    expect(document.querySelector('.etiqueta-hoy')).toBeNull()
    vi.useRealTimers()
  })

  it('si hoy queda fuera del cronograma, no hay línea', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'] })
    vi.setSystemTime(new Date(2026, 5, 1, 10))
    contenedor = mount(LienzoGantt, {
      props: { tareas: TAREAS, enlaces: ENLACES, oscuro: false, colores: COLORES },
      attachTo: document.body,
    })
    await flushPromises()
    await new Promise((resolver) => setTimeout(resolver, 100))

    expect(lineaHoy()).toBeNull()
    expect(document.querySelector('.etiqueta-hoy')).toBeNull()
    vi.useRealTimers()
  })

  it('proporciona los textos en español a la barra de herramientas y quita «Descripción» del editor', async () => {
    montar()
    await flushPromises()

    expect(svar.estado.textoToolbar).toBe('Nueva tarea')
    expect(svar.estado.editorItems.map((i) => i.key)).not.toContain('details')
    expect(svar.estado.editorItems.map((i) => i.key)).toContain('progress')
    const fechas = svar.estado.editorItems.filter((i) => i.key === 'start' || i.key === 'end')
    expect(fechas.map((i) => i.config?.format)).toEqual(['%d/%m/%Y', '%d/%m/%Y'])
  })

  it('la columna de inicio muestra la fecha como dd/mm/aaaa', async () => {
    montar()
    await flushPromises()

    const columnas = svar.estado.props.columns as { id: string; template?: (d: Date) => string }[]
    expect(columnas.map((c) => c.id)).toEqual(['text', 'start', 'duration'])
    expect(columnas[1]!.template!(new Date(2026, 11, 7))).toBe('07/12/2026')
  })

  it('al iniciarse emite «listo» con el contenido tal como lo tiene SVAR', async () => {
    const vista = montar()
    await flushPromises()

    const [contenido] = vista.emitted<[ContenidoGantt]>('listo')![0]!
    expect(contenido.tareas.map((t) => [t.clave, t.inicio, t.fin, t.tipo])).toEqual([
      ['1', '2026-12-07', '2026-12-08', 'tarea'],
      ['2', '2026-12-10', '2026-12-10', 'hito'],
    ])
    expect(contenido.enlaces).toEqual([{ origen: '1', destino: '2', tipo: 'fin_inicio' }])
    expect(vista.emitted('cambio')).toBeUndefined()
  })

  it('emite «cambio» tras las acciones que modifican el diagrama y no tras las demás', async () => {
    const vista = montar()
    await flushPromises()

    svar.estado.tareas[0] = { ...svar.estado.tareas[0], text: 'Análisis funcional' }
    svar.disparar('update-task', { id: 1, inProgress: true })
    svar.disparar('select-task', { id: 1 })
    await flushPromises()
    expect(vista.emitted('cambio')).toBeUndefined()

    svar.disparar('update-task', { id: 1 })
    await flushPromises()
    const [contenido] = vista.emitted<[ContenidoGantt]>('cambio')!.slice(-1)[0]!
    expect(contenido.tareas[0]!.texto).toBe('Análisis funcional')

    svar.estado.enlaces = []
    svar.disparar('delete-link', { id: 5 })
    await flushPromises()
    expect(vista.emitted<[ContenidoGantt]>('cambio')!.slice(-1)[0]![0].enlaces).toEqual([])
  })

  it('añade una tarea, acerca y aleja el zoom a través de la API de SVAR', async () => {
    const vista = montar()
    await flushPromises()
    const expuesto = vista.vm as unknown as {
      anadirTarea: () => void
      acercar: () => void
      alejar: () => void
    }

    expuesto.anadirTarea()
    expuesto.acercar()
    expuesto.alejar()

    const [accion, params] = svar.estado.ejecutadas[0] as [
      string,
      { task: { text: string; type: string; start: Date; end: Date } },
    ]
    expect(accion).toBe('add-task')
    expect(params.task.text).toBe('Nueva tarea')
    expect(params.task.type).toBe('task')
    expect(fechaATexto(params.task.start)).toBe(fechaATexto(new Date()))
    expect(params.task.end.getTime() - params.task.start.getTime()).toBeGreaterThan(0)
    expect(svar.estado.ejecutadas.slice(1)).toEqual([
      ['zoom-scale', { dir: 1 }],
      ['zoom-scale', { dir: -1 }],
    ])
  })

  it('no carga fuentes del CDN de SVAR: los iconos se sirven desde la propia app', async () => {
    const vista = await montar()

    expect(vista.find('[data-svar="Willow"]').attributes('data-fonts')).toBe('false')
  })

  it('pinta las barras con los colores del diagrama y repinta al cambiarlos', async () => {
    const vista = montar()
    await flushPromises()
    const raiz = vista.get('[data-testid="lienzo-gantt"]').element as HTMLElement

    expect(raiz.style.getPropertyValue('--gantt-color-tarea')).toBe('#111111')
    expect(raiz.style.getPropertyValue('--gantt-color-hito')).toBe('#444444')

    await vista.setProps({ colores: { ...COLORES, tarea: '#abcdef' } })
    expect(raiz.style.getPropertyValue('--gantt-color-tarea')).toBe('#abcdef')
    // Cambiar los colores no vuelve a montar el diagrama de SVAR.
    expect(svar.estado.montajes).toBe(1)
  })

  it('las tareas con padre se pintan con el color de las subtareas, también tras moverlas', async () => {
    const vista = montar()
    await flushPromises()
    const estilo = () => vista.find('style[data-testid="estilo-subtareas"]').text()
    expect(estilo()).toBe('')

    svar.estado.tareas = [
      { ...svar.estado.tareas[0], parent: 2, type: 'task' },
      svar.estado.tareas[1]!,
    ]
    svar.disparar('move-task', { id: 1 })
    await flushPromises()

    expect(estilo()).toContain('[data-task-id="1"]')
    expect(estilo()).toContain('var(--gantt-color-subtarea)')
  })

  it('al cambiar a modo oscuro usa WillowDark y conserva los cambios sin guardar', async () => {
    const vista = montar()
    await flushPromises()
    expect(vista.find('[data-svar="Willow"]').exists()).toBe(true)
    svar.estado.tareas[0] = { ...svar.estado.tareas[0], text: 'Cambiada' }

    await vista.setProps({ oscuro: true })
    await flushPromises()

    expect(vista.find('[data-svar="WillowDark"]').exists()).toBe(true)
    expect(svar.estado.montajes).toBe(2)
    expect((svar.estado.props.tasks as { text: string }[])[0]!.text).toBe('Cambiada')
    // El nuevo arranque no es una carga: no reinicia la referencia de cambios.
    expect(vista.emitted('listo')).toHaveLength(1)
    expect(vista.emitted<[ContenidoGantt]>('cambio')!.slice(-1)[0]![0].tareas[0]!.texto).toBe(
      'Cambiada',
    )
  })
})
