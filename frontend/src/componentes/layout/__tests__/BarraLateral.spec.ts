import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { obtenerConfiguracionAlta, obtenerConfiguracionAxasMs3 } from '@/api/altaOportunidades'
import { crearServicio, listarServicios } from '@/api/servicios'
import { SidebarProvider } from '@/componentes/ui/sidebar'
import { useTiendaServicios } from '@/stores/servicios'
import BarraLateral from '../BarraLateral.vue'

vi.mock('@/api/altaOportunidades', () => ({
  obtenerConfiguracionAlta: vi.fn<() => Promise<unknown>>(),
  obtenerConfiguracionAxasMs3: vi.fn<() => Promise<unknown>>(),
}))

vi.mock('@/api/servicios', () => ({
  listarServicios: vi.fn<() => Promise<unknown>>(),
  crearServicio: vi.fn<(datos: unknown) => Promise<unknown>>(),
}))

function definirMatchMedia(): void {
  window.matchMedia = vi.fn<(consulta: string) => unknown>().mockImplementation((consulta) => ({
    matches: false,
    media: consulta,
    addEventListener: vi.fn<() => void>(),
    removeEventListener: vi.fn<() => void>(),
  })) as unknown as typeof window.matchMedia
}

const vistaVacia = { template: '<div />' }

function crearRouter(): Router {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      '/',
      '/tareas',
      '/oportunidades',
      '/oportunidades/anes',
      '/oportunidades/axas-ms3',
      '/servicios',
      '/servicios/:id',
      '/personas',
      '/cpos',
      '/conocimiento',
      '/ajustes',
      '/gantt',
    ].map((path) => ({
      path,
      component: vistaVacia,
    })),
  })
}

async function montarEn(ruta: string) {
  const router = crearRouter()
  await router.push(ruta)
  await router.isReady()
  const wrapper = mount(
    {
      components: { SidebarProvider, BarraLateral },
      template: '<SidebarProvider><BarraLateral /></SidebarProvider>',
    },
    { global: { plugins: [router] } },
  )
  await flushPromises()
  return wrapper
}

beforeEach(() => {
  setActivePinia(createPinia())
  definirMatchMedia()
  vi.mocked(listarServicios).mockResolvedValue([])
  vi.mocked(obtenerConfiguracionAlta).mockResolvedValue({
    valores: null,
    error: null,
    fecha_limite: null,
    fecha_inicio: '28/02/2026',
    nombre_menu: 'Oportunidades Ejemplo',
  })
  vi.mocked(obtenerConfiguracionAxasMs3).mockResolvedValue({
    valores: null,
    error: null,
    fecha_limite: null,
    fecha_inicio: '28/02/2026',
    nombre_menu: 'AXAS Ejemplo',
  })
})

describe('BarraLateral', () => {
  it('muestra los grupos General y Configuración', async () => {
    const wrapper = await montarEn('/')

    expect(wrapper.text()).toContain('General')
    expect(wrapper.text()).toContain('Configuración')
  })

  it.each([
    ['Inicio', '/'],
    ['Mi trabajo', '/tareas'],
    ['Oportunidades', '/oportunidades'],
    ['Oportunidades Ejemplo', '/oportunidades/anes'],
    ['AXAS Ejemplo', '/oportunidades/axas-ms3'],
    ['Servicios', '/servicios'],
    ['Personas', '/personas'],
    ['CPOs', '/cpos'],
    ['Conocimiento', '/conocimiento'],
    ['Ajustes', '/ajustes'],
    ['Gantt', '/gantt'],
  ])('muestra el enlace "%s" que apunta a %s', async (etiqueta, destino) => {
    const wrapper = await montarEn('/')

    const enlace = wrapper.findAll('a').find((a) => a.text() === etiqueta)
    expect(enlace).toBeDefined()
    expect(enlace?.attributes('href')).toBe(destino)
  })

  it('"Gantt" está en Configuración, justo debajo de "Ajustes"', async () => {
    const wrapper = await montarEn('/gantt')

    const enlaces = wrapper.findAll('a')
    const ajustes = enlaces.find((a) => a.text() === 'Ajustes')!
    const gantt = enlaces.find((a) => a.text() === 'Gantt')!
    const itemAjustes = ajustes.element.closest('li')!
    expect(itemAjustes.nextElementSibling).toBe(gantt.element.closest('li'))
    expect(wrapper.findAll('a[aria-current="page"]').map((a) => a.text())).toEqual(['Gantt'])
  })

  it('marca con aria-current="page" solo el enlace de la ruta activa', async () => {
    const wrapper = await montarEn('/tareas')

    const actuales = wrapper.findAll('a[aria-current="page"]')
    expect(actuales).toHaveLength(1)
    expect(actuales[0]?.text()).toBe('Mi trabajo')
  })

  it('"Oportunidades" es un elemento del primer nivel, fuera de "Mi trabajo", con las dos altas debajo', async () => {
    const wrapper = await montarEn('/oportunidades/anes')

    const enlaces = wrapper.findAll('a')
    const oportunidades = enlaces.find((a) => a.text() === 'Oportunidades')!
    const trabajo = enlaces.find((a) => a.text() === 'Mi trabajo')!
    const itemOportunidades = oportunidades.element.closest('li')!
    expect(trabajo.element.closest('li')!.contains(oportunidades.element)).toBe(false)
    expect(itemOportunidades.parentElement).toBe(trabajo.element.closest('li')!.parentElement)
    for (const alta of ['Oportunidades Ejemplo', 'AXAS Ejemplo']) {
      const enlace = enlaces.find((a) => a.text() === alta)!
      expect(itemOportunidades.contains(enlace.element)).toBe(true)
    }
    const actuales = wrapper.findAll('a[aria-current="page"]')
    expect(actuales.map((a) => a.text())).toEqual(['Oportunidades Ejemplo'])
  })

  it('si no se puede leer la configuración, la entrada del alta usa el nombre predeterminado', async () => {
    vi.mocked(obtenerConfiguracionAlta).mockRejectedValue(new Error('Bad Gateway'))
    const wrapper = await montarEn('/')

    const alta = wrapper.findAll('a').find((a) => a.text() === 'Alta de oportunidades')
    expect(alta?.attributes('href')).toBe('/oportunidades/anes')
  })

  it('en la ruta del alta AXAS MS3 solo se marca su enlace', async () => {
    const wrapper = await montarEn('/oportunidades/axas-ms3')

    const actuales = wrapper.findAll('a[aria-current="page"]')
    expect(actuales.map((a) => a.text())).toEqual(['AXAS Ejemplo'])
  })

  it('si no se puede leer la configuración de AXAS MS3, su entrada usa el nombre predeterminado', async () => {
    vi.mocked(obtenerConfiguracionAxasMs3).mockRejectedValue(new Error('Bad Gateway'))
    const wrapper = await montarEn('/')

    const alta = wrapper.findAll('a').find((a) => a.text() === 'Oportunidades AXAS MS3')
    expect(alta?.attributes('href')).toBe('/oportunidades/axas-ms3')
  })

  it('"Servicios" va justo después de "Oportunidades" en el grupo General', async () => {
    const wrapper = await montarEn('/')

    const enlaces = wrapper.findAll('a')
    const oportunidades = enlaces.find((a) => a.text() === 'Oportunidades')!
    const servicios = enlaces.find((a) => a.text() === 'Servicios')!
    const itemOportunidades = oportunidades.element.closest('li')!
    expect(itemOportunidades.nextElementSibling).toBe(servicios.element.closest('li'))
  })

  it('"Personas" y "CPOs" van justo después de "Servicios"', async () => {
    const wrapper = await montarEn('/')

    const enlaces = wrapper.findAll('a')
    const item = (texto: string) => enlaces.find((a) => a.text() === texto)!.element.closest('li')!
    expect(item('Servicios').nextElementSibling).toBe(item('Personas'))
    expect(item('Personas').nextElementSibling).toBe(item('CPOs'))
  })

  it('sin servicios, "Servicios" no tiene subapartados', async () => {
    const wrapper = await montarEn('/')

    const itemServicios = wrapper
      .findAll('a')
      .find((a) => a.text() === 'Servicios')!
      .element.closest('li')!
    expect(itemServicios.querySelectorAll('a')).toHaveLength(1)
  })

  it('carga los servicios al montarse y los muestra como subapartados «Cliente – Nombre»', async () => {
    vi.mocked(listarServicios).mockResolvedValue([
      { id: 1, cliente: 'Acme', nombre: 'Hosting' },
      { id: 2, cliente: 'Zeta', nombre: 'Soporte' },
    ])
    const wrapper = await montarEn('/servicios/2')

    expect(listarServicios).toHaveBeenCalledOnce()
    const itemServicios = wrapper
      .findAll('a')
      .find((a) => a.text() === 'Servicios')!
      .element.closest('li')!
    const hijos = [...itemServicios.querySelectorAll('a')].slice(1)
    expect(hijos.map((a) => [a.textContent?.trim(), a.getAttribute('href')])).toEqual([
      ['Acme – Hosting', '/servicios/1'],
      ['Zeta – Soporte', '/servicios/2'],
    ])
    const actuales = wrapper.findAll('a[aria-current="page"]')
    expect(actuales.map((a) => a.text())).toEqual(['Zeta – Soporte'])
  })

  it('un servicio recién creado aparece en la barra sin recargar', async () => {
    const wrapper = await montarEn('/servicios')
    const tienda = useTiendaServicios()
    vi.mocked(crearServicio).mockResolvedValue({ id: 9, cliente: 'Beta', nombre: 'Web' })

    await tienda.crear({ cliente: 'Beta', nombre: 'Web' })
    await flushPromises()

    const enlace = wrapper.findAll('a').find((a) => a.text() === 'Beta – Web')
    expect(enlace?.attributes('href')).toBe('/servicios/9')
  })
})
