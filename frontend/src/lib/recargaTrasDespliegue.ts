import type { Router } from 'vue-router'

// Tras un redespliegue, los chunks del bundle anterior desaparecen (sus nombres
// llevan hash). Una pestaña abierta desde antes que navega a una vista cargada
// bajo demanda falla al importarla y Vue Router aborta la navegación sin avisar.
// En ese caso se carga la página completa en la ruta de destino, que trae el
// bundle nuevo. Se recarga una sola vez por destino para no entrar en bucle si
// el chunk falta de verdad.

const CLAVE = 'gestor-tareas:recarga-tras-despliegue'

// Mensajes de Chrome, Firefox y Safari al fallar un import() dinámico, y el de
// Vite al fallar la precarga del CSS de un chunk.
const MENSAJES_CHUNK = [
  'Failed to fetch dynamically imported module',
  'error loading dynamically imported module',
  'Importing a module script failed',
  'Unable to preload CSS',
]

export function esErrorDeCargaDeChunk(error: unknown): boolean {
  const mensaje = error instanceof Error ? error.message : String(error)
  return MENSAJES_CHUNK.some((fragmento) => mensaje.includes(fragmento))
}

function yaRecargado(destino: string): boolean {
  try {
    return sessionStorage.getItem(CLAVE) === destino
  } catch {
    return false
  }
}

function marcarRecargado(destino: string): void {
  try {
    sessionStorage.setItem(CLAVE, destino)
  } catch {
    // Sin almacenamiento no hay protección contra bucles, pero la recarga sigue
    // siendo mejor que una navegación que no hace nada.
  }
}

export function instalarRecargaTrasDespliegue(router: Router): void {
  router.onError((error, destino) => {
    if (!esErrorDeCargaDeChunk(error)) return
    if (yaRecargado(destino.fullPath)) return
    marcarRecargado(destino.fullPath)
    window.location.assign(destino.fullPath)
  })
  // Una navegación que llega a su destino libera la protección para el futuro.
  router.afterEach((_destino, _origen, fallo) => {
    if (fallo) return
    try {
      sessionStorage.removeItem(CLAVE)
    } catch {
      // Ignorado: ver marcarRecargado.
    }
  })
}
