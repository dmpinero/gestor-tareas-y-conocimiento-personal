import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'

import { instalarRecargaTrasDespliegue } from '@/lib/recargaTrasDespliegue'

// Tras un redespliegue, una pestaña abierta con el bundle anterior pide chunks
// que ya no existen: la navegación debe terminar en una carga completa de la
// ruta de destino, en vez de quedarse sin hacer nada.
function crearRouter(cargarVista: () => Promise<unknown>): Router {
  const vacia = { template: '<div />' }
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/gantt', component: vacia },
      { path: '/gantt/:id', component: cargarVista as never },
      { path: '/fallo', component: vacia },
    ],
  })
  instalarRecargaTrasDespliegue(router)
  return router
}

const chunkInexistente = (): Promise<unknown> =>
  Promise.reject(
    new TypeError(
      'Failed to fetch dynamically imported module: http://x/assets/VistaDiagramaGantt-viejo.js',
    ),
  )

describe('instalarRecargaTrasDespliegue', () => {
  const assign = vi.fn()

  beforeEach(() => {
    sessionStorage.clear()
    assign.mockReset()
    vi.stubGlobal('location', { ...window.location, assign })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('si falta el chunk de la vista, recarga la página en la ruta de destino', async () => {
    const router = crearRouter(chunkInexistente)
    await router.push('/gantt')

    await router.push('/gantt/1').catch(() => undefined)

    expect(assign).toHaveBeenCalledWith('/gantt/1')
  })

  it('no recarga en bucle si el chunk sigue faltando tras recargar', async () => {
    const router = crearRouter(chunkInexistente)
    await router.push('/gantt')

    await router.push('/gantt/1').catch(() => undefined)
    await router.push('/gantt/1').catch(() => undefined)

    expect(assign).toHaveBeenCalledTimes(1)
  })

  it('otros errores de navegación no recargan la página', async () => {
    const router = crearRouter(() => Promise.reject(new Error('fallo de la vista')))
    await router.push('/gantt')

    await router.push('/gantt/1').catch(() => undefined)

    expect(assign).not.toHaveBeenCalled()
  })
})
