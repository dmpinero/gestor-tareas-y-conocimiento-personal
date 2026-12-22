import { mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, describe, expect, it } from 'vitest'
import { h, type Component } from 'vue'

import { compararNumero, compararTexto } from '@/composables/useOrdenacionTabla'
import TablaDatos, { type ColumnaTabla } from '../TablaDatos.vue'

// La tabla de resultados común: tarjeta con buscador y contador, cabecera con
// orden por columna, filas en cebra, columnas numéricas a la derecha, acciones
// al final y un estado vacío que permite limpiar la búsqueda.
interface Fila {
  id: number
  nombre: string
  horas: number | null
}

const FILAS: Fila[] = [
  { id: 1, nombre: 'Ana Pérez', horas: 12 },
  { id: 2, nombre: 'Álvaro Gil', horas: null },
  { id: 3, nombre: 'Luis Gómez', horas: 3 },
]

const COLUMNAS: ColumnaTabla<Fila>[] = [
  { clave: 'nombre', titulo: 'Nombre', ordenar: (a, b) => compararTexto(a.nombre, b.nombre) },
  {
    clave: 'horas',
    titulo: 'Horas',
    numerica: true,
    ordenar: {
      esNulo: (f) => f.horas === null,
      comparar: (a, b) => compararNumero(a.horas!, b.horas!),
    },
  },
  { clave: 'nota', titulo: 'Nota' },
]

let contenedor: VueWrapper | undefined

function montar(props: Record<string, unknown> = {}, slots: Record<string, unknown> = {}) {
  contenedor = mount(TablaDatos as Component, {
    props: {
      filas: FILAS,
      columnas: COLUMNAS,
      claveFila: (f: Fila) => f.id,
      textoBusqueda: (f: Fila) => [f.nombre],
      etiqueta: 'Personas',
      nombrePlural: 'personas',
      ...props,
    },
    slots,
    attachTo: document.body,
  })
  return contenedor
}

function celdas(vista: VueWrapper, columna: number): string[] {
  return vista.findAll('tbody tr').map((f) => f.findAll('td')[columna]!.text())
}

function cabecera(vista: VueWrapper, titulo: string) {
  const th = vista.findAll('thead th').find((t) => t.text() === titulo)
  if (!th) throw new Error(`No hay cabecera ${titulo}`)
  return th
}

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('TablaDatos', () => {
  it('pinta una fila por elemento, con la tabla etiquetada y el contador total', () => {
    const vista = montar()

    expect(vista.get('table').attributes('aria-label')).toBe('Personas')
    expect(vista.findAll('thead th').map((t) => t.text())).toEqual(['Nombre', 'Horas', 'Nota'])
    expect(celdas(vista, 0)).toEqual(['Ana Pérez', 'Álvaro Gil', 'Luis Gómez'])
    expect(celdas(vista, 1)).toEqual(['12', '—', '3'])
    expect(vista.get('[data-contador]').text()).toBe('3 personas')
    expect(vista.findAll('tbody tr')[1]!.classes().join(' ')).toContain('color-mix')
  })

  it('las columnas numéricas van a la derecha con cifras tabulares', () => {
    const vista = montar()

    expect(cabecera(vista, 'Horas').classes()).toContain('text-right')
    expect(vista.findAll('tbody tr')[0]!.findAll('td')[1]!.classes()).toEqual(
      expect.arrayContaining(['text-right', 'tabular-nums', 'whitespace-nowrap']),
    )
    // Las de texto sí pueden partirse en varias líneas.
    expect(vista.findAll('tbody tr')[0]!.findAll('td')[0]!.classes()).toContain('whitespace-normal')
  })

  it('busca sin distinguir mayúsculas ni acentos y actualiza el contador', async () => {
    const vista = montar()

    await vista.get('input[type="search"]').setValue('ALVARO')

    expect(celdas(vista, 0)).toEqual(['Álvaro Gil'])
    expect(vista.get('[data-contador]').text()).toBe('1 de 3 personas')
  })

  it('sin coincidencias lo dice y permite limpiar la búsqueda', async () => {
    const vista = montar()
    await vista.get('input[type="search"]').setValue('xyz')

    expect(vista.findAll('tbody tr')).toHaveLength(0)
    expect(vista.get('[data-sin-resultados]').text()).toContain('Ninguna fila coincide con «xyz».')

    const limpiar = vista.findAll('button').find((b) => b.text() === 'Limpiar búsqueda')!
    await limpiar.trigger('click')

    expect(celdas(vista, 0)).toHaveLength(3)
    expect((vista.get('input[type="search"]').element as HTMLInputElement).value).toBe('')
  })

  it('ordena al pulsar una cabecera y alterna la dirección; las vacías quedan al final', async () => {
    const vista = montar()
    const boton = (titulo: string) => cabecera(vista, titulo).get('button')

    await boton('Nombre').trigger('click')
    expect(celdas(vista, 0)).toEqual(['Álvaro Gil', 'Ana Pérez', 'Luis Gómez'])
    expect(cabecera(vista, 'Nombre').attributes('aria-sort')).toBe('ascending')

    await boton('Nombre').trigger('click')
    expect(celdas(vista, 0)).toEqual(['Luis Gómez', 'Ana Pérez', 'Álvaro Gil'])
    expect(cabecera(vista, 'Nombre').attributes('aria-sort')).toBe('descending')

    await boton('Horas').trigger('click')
    expect(celdas(vista, 1)).toEqual(['3', '12', '—'])
    expect(cabecera(vista, 'Nombre').attributes('aria-sort')).toBeUndefined()
    await boton('Horas').trigger('click')
    expect(celdas(vista, 1)).toEqual(['12', '3', '—'])
  })

  it('la ayuda de una columna se muestra al pasar por su cabecera', () => {
    const vista = montar({
      columnas: [{ ...COLUMNAS[0]!, ayuda: 'Nombre y apellidos' }, ...COLUMNAS.slice(1)],
    })

    expect(cabecera(vista, 'Nombre').attributes('title')).toBe('Nombre y apellidos')
    expect(cabecera(vista, 'Horas').attributes('title')).toBeUndefined()
  })

  it('una columna sin comparador no se puede ordenar', () => {
    const vista = montar()

    expect(cabecera(vista, 'Nota').find('button').exists()).toBe(false)
  })

  it('aplica el orden inicial', () => {
    const vista = montar({ ordenInicial: { clave: 'nombre', direccion: 'asc' } })

    expect(celdas(vista, 0)).toEqual(['Álvaro Gil', 'Ana Pérez', 'Luis Gómez'])
  })

  it('usa los slots de celda, de acciones y de la barra', () => {
    const vista = montar(
      {},
      {
        'celda-nombre': ({ fila }: { fila: Fila }) =>
          h('a', { href: `/p/${fila.id}` }, fila.nombre),
        acciones: ({ fila }: { fila: Fila }) => h('button', `Editar ${fila.nombre}`),
        barra: () => h('button', 'Nueva persona'),
      },
    )

    expect(vista.get('tbody tr a').attributes('href')).toBe('/p/1')
    const cabeceras = vista.findAll('thead th')
    expect(cabeceras[cabeceras.length - 1]!.text()).toBe('Acciones')
    const primera = vista.findAll('tbody tr')[0]!.findAll('td')
    expect(primera[primera.length - 1]!.text()).toBe('Editar Ana Pérez')
    expect(vista.findAll('button').some((b) => b.text() === 'Nueva persona')).toBe(true)
  })

  it('añade a cada fila sus atributos y clases propias', () => {
    const vista = montar({
      atributosFila: (f: Fila) => ({ 'data-persona': String(f.id) }),
      claseFila: (f: Fila) => (f.horas === null ? 'fila-sin-horas' : ''),
    })

    const filas = vista.findAll('tbody tr')
    expect(filas.map((f) => f.attributes('data-persona'))).toEqual(['1', '2', '3'])
    expect(filas[1]!.classes()).toContain('fila-sin-horas')
    expect(filas[0]!.classes()).not.toContain('fila-sin-horas')
  })

  it('el pie recibe las filas visibles (tras buscar) y va en un tfoot', async () => {
    const vista = montar(
      {},
      {
        pie: ({ filas }: { filas: Fila[] }) =>
          h('tr', [h('td', `Total: ${filas.reduce((t, f) => t + (f.horas ?? 0), 0)}`)]),
      },
    )
    expect(vista.get('tfoot').text()).toBe('Total: 15')

    await vista.get('input[type="search"]').setValue('luis')

    expect(vista.get('tfoot').text()).toBe('Total: 3')
  })

  it('sin filas muestra el texto de vacío en lugar de la tabla', () => {
    const vista = montar({ filas: [], vacio: 'Todavía no hay personas.' })

    expect(vista.find('table').exists()).toBe(false)
    expect(vista.text()).toContain('Todavía no hay personas.')
  })

  it('mientras carga lo indica', () => {
    const vista = montar({ filas: [], cargando: true })

    expect(vista.text()).toContain('Cargando…')
  })
})
