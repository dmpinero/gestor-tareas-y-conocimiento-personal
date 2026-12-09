import { describe, expect, it } from 'vitest'
import router from '../index'

describe('router', () => {
  it.each([
    ['/', 'inicio'],
    ['/tareas', 'tareas'],
    ['/conocimiento', 'conocimiento'],
    ['/ajustes', 'ajustes'],
    ['/foco/historial', 'historial-foco'],
    ['/servicios', 'servicios'],
    ['/servicios/3', 'servicio'],
    ['/personas', 'personas'],
    ['/personas/3', 'persona'],
    ['/cpos', 'cpos'],
    ['/cpos/3', 'cpo'],
    ['/gantt', 'gantt'],
    ['/gantt/3', 'diagrama-gantt'],
  ])('resuelve %s a la ruta con nombre "%s"', (ruta, nombre) => {
    expect(router.resolve(ruta).name).toBe(nombre)
  })

  it('la página de un servicio recibe su id como parámetro', () => {
    expect(router.resolve('/servicios/42').params).toEqual({ id: '42' })
  })

  it.each(['/personas/42', '/cpos/42', '/gantt/42'])(
    'la página %s recibe su id como parámetro',
    (ruta) => {
      expect(router.resolve(ruta).params).toEqual({ id: '42' })
    },
  )

  it('una ruta desconocida no coincide con ninguna vista', () => {
    expect(router.resolve('/no-existe').matched).toHaveLength(0)
  })
})
