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
  ])('resuelve %s a la ruta con nombre "%s"', (ruta, nombre) => {
    expect(router.resolve(ruta).name).toBe(nombre)
  })

  it('la página de un servicio recibe su id como parámetro', () => {
    expect(router.resolve('/servicios/42').params).toEqual({ id: '42' })
  })

  it('una ruta desconocida no coincide con ninguna vista', () => {
    expect(router.resolve('/no-existe').matched).toHaveLength(0)
  })
})
