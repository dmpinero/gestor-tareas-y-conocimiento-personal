import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { toBlob } from 'html-to-image'
import {
  ATRIBUTO_SIN_SNAPSHOT,
  familiasUsadas,
  fijarEstilosSvg,
  hacerSnapshot,
  incluirEnSnapshot,
  nombreArchivoSnapshot,
} from '@/lib/snapshot'

vi.mock('html-to-image', () => ({
  toBlob: vi.fn<(nodo: HTMLElement, opciones?: unknown) => Promise<Blob | null>>(),
}))

// «Snapshot» de una pantalla: un PNG de un elemento sin los controles marcados
// con `data-sin-snapshot`, que se descarga y, si el navegador lo permite, se
// copia al portapapeles.
describe('nombreArchivoSnapshot', () => {
  it('nombre sin acentos ni signos, con la fecha y la hora, en .png', () => {
    expect(
      nombreArchivoSnapshot(
        'CODE003. Modernización de aplicaciones con IA',
        new Date(2026, 11, 23, 9, 5),
      ),
    ).toBe('CODE003-Modernizacion-de-aplicaciones-con-IA-2026-12-23-0905.png')
  })

  it('sin nombre usable, «snapshot»; los nombres largos se recortan', () => {
    expect(nombreArchivoSnapshot('¿¡!?', new Date(2026, 0, 2, 14, 30))).toBe(
      'snapshot-2026-01-02-1430.png',
    )
    const largo = nombreArchivoSnapshot('a'.repeat(200), new Date(2026, 0, 2, 14, 30))
    expect(largo).toBe(`${'a'.repeat(80)}-2026-01-02-1430.png`)
  })
})

describe('incluirEnSnapshot', () => {
  it('deja fuera los elementos marcados y todo lo demás dentro', () => {
    const marcado = document.createElement('div')
    marcado.setAttribute(ATRIBUTO_SIN_SNAPSHOT, '')

    expect(incluirEnSnapshot(marcado)).toBe(false)
    expect(incluirEnSnapshot(document.createElement('div'))).toBe(true)
    expect(incluirEnSnapshot(document.createTextNode('texto'))).toBe(true)
  })
})

describe('fijarEstilosSvg', () => {
  it('copia a atributos el relleno y el trazo calculados de los SVG y los restaura después', () => {
    const contenedor = document.createElement('div')
    contenedor.innerHTML =
      '<svg><polyline style="fill: none; stroke: rgb(1, 2, 3); stroke-width: 2px" fill="red"></polyline></svg>'
    document.body.append(contenedor)
    const linea = contenedor.querySelector('polyline')!

    const restaurar = fijarEstilosSvg(contenedor)
    expect(linea.getAttribute('fill')).toBe('none')
    expect(linea.getAttribute('stroke')).toBe('rgb(1, 2, 3)')
    expect(linea.getAttribute('stroke-width')).toBe('2px')

    restaurar()
    expect(linea.getAttribute('fill')).toBe('red')
    expect(linea.hasAttribute('stroke')).toBe(false)
    expect(linea.hasAttribute('stroke-width')).toBe(false)
    contenedor.remove()
  })
})

describe('familiasUsadas', () => {
  it('reúne las fuentes de los elementos y de sus ::before/::after (los iconos)', () => {
    const contenedor = document.createElement('div')
    contenedor.style.fontFamily = 'Inter, sans-serif'
    contenedor.innerHTML = '<i class="icono"></i>'
    document.body.append(contenedor)
    const original = window.getComputedStyle
    vi.spyOn(window, 'getComputedStyle').mockImplementation((elemento, pseudo) => {
      const estilo = original(elemento)
      if (pseudo === '::before' && (elemento as Element).classList.contains('icono')) {
        return { ...estilo, fontFamily: '"wx-icons"' } as CSSStyleDeclaration
      }
      return estilo
    })

    expect([...familiasUsadas(contenedor)].sort()).toEqual(['inter', 'sans-serif', 'wx-icons'])
    vi.restoreAllMocks()
    contenedor.remove()
  })
})

describe('hacerSnapshot', () => {
  const PNG = new Blob(['png'], { type: 'image/png' })
  let enlaces: HTMLAnchorElement[]

  beforeEach(() => {
    vi.mocked(toBlob).mockResolvedValue(PNG)
    enlaces = []
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      enlaces.push(this)
    })
    URL.createObjectURL = vi.fn<(blob: Blob) => string>(() => 'blob:snapshot')
    URL.revokeObjectURL = vi.fn<(url: string) => void>()
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  it('captura el elemento sin los marcados, con fondo, y descarga el PNG con su nombre', async () => {
    const elemento = document.createElement('section')

    await hacerSnapshot(elemento, 'Plan.png')

    const [nodo, opciones] = vi.mocked(toBlob).mock.calls[0]!
    expect(nodo).toBe(elemento)
    expect((opciones as { filter: unknown }).filter).toBe(incluirEnSnapshot)
    expect((opciones as { backgroundColor?: string }).backgroundColor).toBeTruthy()
    expect(enlaces).toHaveLength(1)
    expect(enlaces[0]!.download).toBe('Plan.png')
    expect(enlaces[0]!.href).toBe('blob:snapshot')
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:snapshot')
  })

  it('además la copia al portapapeles si el navegador lo permite', async () => {
    const escribir = vi.fn<(items: unknown[]) => Promise<void>>().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { ...navigator, clipboard: { write: escribir } })
    vi.stubGlobal(
      'ClipboardItem',
      class {
        constructor(public datos: Record<string, Blob>) {}
      },
    )

    const resultado = await hacerSnapshot(document.createElement('section'), 'Plan.png')

    expect(resultado).toEqual({ copiada: true })
    const [item] = escribir.mock.calls[0]![0] as { datos: Record<string, Blob> }[]
    expect(item!.datos['image/png']).toBe(PNG)
  })

  it('sin portapapeles (o si falla) solo descarga', async () => {
    vi.stubGlobal('navigator', { ...navigator, clipboard: undefined })
    expect(await hacerSnapshot(document.createElement('section'), 'Plan.png')).toEqual({
      copiada: false,
    })

    vi.stubGlobal('navigator', {
      ...navigator,
      clipboard: { write: () => Promise.reject(new Error('Sin permiso')) },
    })
    vi.stubGlobal('ClipboardItem', class {})
    expect(await hacerSnapshot(document.createElement('section'), 'Plan.png')).toEqual({
      copiada: false,
    })
    expect(enlaces).toHaveLength(2)
  })

  it('si no se puede generar la imagen, falla con un mensaje claro', async () => {
    vi.mocked(toBlob).mockResolvedValue(null)

    await expect(hacerSnapshot(document.createElement('section'), 'Plan.png')).rejects.toThrow(
      'No se pudo generar la captura.',
    )
    expect(enlaces).toHaveLength(0)
  })
})
