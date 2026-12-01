import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ErrorApi } from '@/api/cliente'
import { crearPersona, eliminarPersona, listarPersonas, renombrarPersona } from '@/api/personas'
import { useTiendaPersonas } from '../personas'

vi.mock('@/api/personas', () => ({
  listarPersonas: vi.fn<() => Promise<unknown>>(),
  crearPersona: vi.fn<(nombre: string) => Promise<unknown>>(),
  renombrarPersona: vi.fn<(id: number, nombre: string) => Promise<unknown>>(),
  eliminarPersona: vi.fn<(id: number) => Promise<unknown>>(),
}))

beforeEach(() => {
  setActivePinia(createPinia())
  vi.clearAllMocks()
  vi.mocked(listarPersonas).mockResolvedValue([
    { id: 1, nombre: 'Ana' },
    { id: 2, nombre: 'Luis' },
  ])
})

describe('tienda de personas', () => {
  it('carga la lista', async () => {
    const tienda = useTiendaPersonas()
    await tienda.cargar()
    expect(tienda.personas.map((p) => p.nombre)).toEqual(['Ana', 'Luis'])
  })

  it('crea y coloca por nombre sin distinguir mayúsculas ni acentos', async () => {
    const tienda = useTiendaPersonas()
    await tienda.cargar()
    vi.mocked(crearPersona).mockResolvedValue({ id: 3, nombre: 'álvaro' })

    expect(await tienda.crear('álvaro')).toEqual({ id: 3, nombre: 'álvaro' })
    expect(tienda.personas.map((p) => p.nombre)).toEqual(['álvaro', 'Ana', 'Luis'])
  })

  it('renombra y elimina', async () => {
    const tienda = useTiendaPersonas()
    await tienda.cargar()
    vi.mocked(renombrarPersona).mockResolvedValue({ id: 1, nombre: 'Zoe' })
    vi.mocked(eliminarPersona).mockResolvedValue(undefined)

    expect(await tienda.renombrar(1, 'Zoe')).toBe(true)
    expect(tienda.personas.map((p) => p.nombre)).toEqual(['Luis', 'Zoe'])
    expect(await tienda.eliminar(2)).toBe(true)
    expect(tienda.personas.map((p) => p.nombre)).toEqual(['Zoe'])
  })

  it('si la API falla guarda el mensaje y deja la lista como estaba', async () => {
    const tienda = useTiendaPersonas()
    await tienda.cargar()
    vi.mocked(eliminarPersona).mockRejectedValue(
      new ErrorApi(409, 'La persona está en uso y no puede eliminarse.'),
    )

    expect(await tienda.eliminar(1)).toBe(false)
    expect(tienda.error).toBe('La persona está en uso y no puede eliminarse.')
    expect(tienda.personas).toHaveLength(2)
  })
})
