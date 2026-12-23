import { toBlob } from 'html-to-image'

// «Snapshot» de una pantalla: un PNG de un elemento tal como se ve, sin los
// controles marcados con `data-sin-snapshot` (botones, avisos…). Se descarga y,
// si el navegador lo permite, también se copia al portapapeles para pegarlo
// directamente en un correo o un documento.

/** Atributo que deja un elemento (y lo que contiene) fuera de la captura. */
export const ATRIBUTO_SIN_SNAPSHOT = 'data-sin-snapshot'

const LARGO_MAXIMO_NOMBRE = 80

function dosCifras(valor: number): string {
  return String(valor).padStart(2, '0')
}

/** «CODE003. Modernización…» + fecha → «CODE003-Modernizacion…-2026-12-23-0905.png». */
export function nombreArchivoSnapshot(nombre: string, fecha: Date): string {
  const base =
    nombre
      .normalize('NFD')
      .replace(/[̀-ͯ]/g, '')
      .replace(/[^A-Za-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, LARGO_MAXIMO_NOMBRE)
      .replace(/-+$/, '') || 'snapshot'
  const dia = `${fecha.getFullYear()}-${dosCifras(fecha.getMonth() + 1)}-${dosCifras(fecha.getDate())}`
  const hora = `${dosCifras(fecha.getHours())}${dosCifras(fecha.getMinutes())}`
  return `${base}-${dia}-${hora}.png`
}

/** Filtro de la captura: todo salvo los elementos marcados. */
export function incluirEnSnapshot(nodo: Node): boolean {
  return !(nodo instanceof Element && nodo.hasAttribute(ATRIBUTO_SIN_SNAPSHOT))
}

function descargar(blob: Blob, nombre: string): void {
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = nombre
  enlace.click()
  URL.revokeObjectURL(url)
}

async function copiarAlPortapapeles(blob: Blob): Promise<boolean> {
  try {
    if (!navigator.clipboard?.write || typeof ClipboardItem === 'undefined') return false
    await navigator.clipboard.write([new ClipboardItem({ [blob.type]: blob })])
    return true
  } catch {
    // Sin permiso o sin soporte: basta con la descarga.
    return false
  }
}

// --- SVG: relleno y trazo fijados como atributos ------------------------------
// Al copiar el DOM, las líneas SVG (p. ej. las dependencias del Gantt) pierden el
// `fill: none` que les da el CSS y salen rellenas de negro. Mientras dura la
// captura se fijan como atributos los valores calculados y después se restauran.
const PROPIEDADES_SVG = ['fill', 'stroke', 'stroke-width', 'stroke-dasharray'] as const

export function fijarEstilosSvg(raiz: HTMLElement): () => void {
  const anteriores: [Element, string, string | null][] = []
  for (const elemento of raiz.querySelectorAll('svg *')) {
    const estilo = getComputedStyle(elemento)
    for (const propiedad of PROPIEDADES_SVG) {
      const valor = estilo.getPropertyValue(propiedad)
      if (!valor) continue
      anteriores.push([elemento, propiedad, elemento.getAttribute(propiedad)])
      elemento.setAttribute(propiedad, valor)
    }
  }
  return () => {
    for (const [elemento, propiedad, anterior] of anteriores.reverse()) {
      if (anterior === null) elemento.removeAttribute(propiedad)
      else elemento.setAttribute(propiedad, anterior)
    }
  }
}

// --- Fuentes, incluidas las de los iconos ---------------------------------------
// La librería solo incrusta las fuentes que usan los elementos, no las de sus
// ::before/::after, que es donde se dibujan los iconos (la fuente `wx-icons` de
// SVAR): sin ella salen como cuadrados. Se incrustan aquí todas las usadas.
function familias(valor: string): string[] {
  return valor
    .split(',')
    .map((familia) =>
      familia
        .trim()
        .replace(/^["']|["']$/g, '')
        .toLowerCase(),
    )
    .filter(Boolean)
}

/** Las familias de fuentes que usan `raiz`, sus descendientes y sus ::before/::after. */
export function familiasUsadas(raiz: HTMLElement): Set<string> {
  const usadas = new Set<string>()
  for (const elemento of [raiz, ...raiz.querySelectorAll('*')]) {
    for (const pseudo of [null, '::before', '::after']) {
      for (const familia of familias(getComputedStyle(elemento, pseudo).fontFamily ?? '')) {
        usadas.add(familia)
      }
    }
  }
  return usadas
}

async function comoDataUrl(url: string): Promise<string> {
  const respuesta = await fetch(url)
  if (!respuesta.ok) throw new Error(`No se pudo cargar ${url}`)
  const blob = await respuesta.blob()
  return await new Promise((resolver, rechazar) => {
    const lector = new FileReader()
    lector.onload = () => resolver(String(lector.result))
    lector.onerror = () => rechazar(lector.error)
    lector.readAsDataURL(blob)
  })
}

/** Las reglas @font-face de las familias usadas, con sus ficheros incrustados. */
async function cssFuentes(usadas: Set<string>): Promise<string> {
  const reglas: string[] = []
  for (const hoja of document.styleSheets) {
    let lista: CSSRuleList
    try {
      lista = hoja.cssRules
    } catch {
      continue // Hoja de otro origen: no se puede leer.
    }
    for (const regla of lista) {
      if (!(regla instanceof CSSFontFaceRule)) continue
      const familia = familias(regla.style.getPropertyValue('font-family'))[0]
      if (!familia || !usadas.has(familia)) continue
      const base = hoja.href ?? location.href
      let css = regla.cssText
      for (const [, url] of css.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/g)) {
        if (!url || url.startsWith('data:')) continue
        try {
          css = css.replace(url, await comoDataUrl(new URL(url, base).href))
        } catch {
          // Sin ese fichero, la fuente usa los otros formatos de la regla.
        }
      }
      reglas.push(css)
    }
  }
  return reglas.join('\n')
}

/** El primer fondo no transparente desde `elemento` hacia arriba (la captura
 * no hereda el de sus contenedores). */
function fondoDe(elemento: HTMLElement): string {
  for (let actual: HTMLElement | null = elemento; actual; actual = actual.parentElement) {
    const fondo = getComputedStyle(actual).backgroundColor
    if (fondo && fondo !== 'transparent' && !/rgba\(.*,\s*0\)$/.test(fondo)) return fondo
  }
  return '#ffffff'
}

/** Captura `elemento` en PNG (con el fondo de la página, no transparente), lo
 * descarga como `nombre` e intenta copiarlo al portapapeles. */
export async function hacerSnapshot(
  elemento: HTMLElement,
  nombre: string,
): Promise<{ copiada: boolean }> {
  const fontEmbedCSS = await cssFuentes(familiasUsadas(elemento))
  const restaurar = fijarEstilosSvg(elemento)
  let blob: Blob | null
  try {
    blob = await toBlob(elemento, {
      filter: incluirEnSnapshot,
      backgroundColor: fondoDe(elemento),
      pixelRatio: Math.max(window.devicePixelRatio || 1, 2),
      ...(fontEmbedCSS ? { fontEmbedCSS } : {}),
    })
  } finally {
    restaurar()
  }
  if (!blob) throw new Error('No se pudo generar la captura.')
  descargar(blob, nombre)
  return { copiada: await copiarAlPortapapeles(blob) }
}
