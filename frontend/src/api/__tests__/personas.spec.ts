import { beforeEach, describe, expect, it, vi } from 'vitest'

import { clienteApi } from '@/api/cliente'
import {
  asignarPersonasServicio,
  crearPersona,
  eliminarPersona,
  listarConsumosPersona,
  listarCposPersona,
  listarPersonas,
  listarPersonasServicio,
  renombrarPersona,
} from '@/api/personas'

vi.mock('@/api/cliente', async (original) => ({
  ...(await original()),
  clienteApi: {
    obtener: vi.fn<(...args: unknown[]) => unknown>(),
    crear: vi.fn<(...args: unknown[]) => unknown>(),
    actualizar: vi.fn<(...args: unknown[]) => unknown>(),
    eliminar: vi.fn<(...args: unknown[]) => unknown>(),
  },
}))

const PERSONA = { id: 3, nombre: 'Ana Pérez Gil' }

beforeEach(() => {
  vi.clearAllMocks()
})

describe('api de personas', () => {
  it('lista, crea, renombra y elimina personas', async () => {
    vi.mocked(clienteApi.obtener).mockResolvedValue([PERSONA])
    vi.mocked(clienteApi.crear).mockResolvedValue(PERSONA)
    vi.mocked(clienteApi.actualizar).mockResolvedValue(PERSONA)
    vi.mocked(clienteApi.eliminar).mockResolvedValue(undefined)

    expect(await listarPersonas()).toEqual([PERSONA])
    expect(clienteApi.obtener).toHaveBeenCalledWith('/personas')
    expect(await crearPersona('Ana Pérez Gil')).toEqual(PERSONA)
    expect(clienteApi.crear).toHaveBeenCalledWith('/personas', { nombre: 'Ana Pérez Gil' })
    expect(await renombrarPersona(3, 'Ana')).toEqual(PERSONA)
    expect(clienteApi.actualizar).toHaveBeenCalledWith('/personas/3', { nombre: 'Ana' })
    await eliminarPersona(3)
    expect(clienteApi.eliminar).toHaveBeenCalledWith('/personas/3')
  })

  it('lee el histórico de consumos de una persona', async () => {
    vi.mocked(clienteApi.obtener).mockResolvedValue([])

    expect(await listarConsumosPersona(3)).toEqual([])
    expect(clienteApi.obtener).toHaveBeenCalledWith('/personas/3/consumos')
  })

  it('lee las CPOs de una persona', async () => {
    vi.mocked(clienteApi.obtener).mockResolvedValue([])

    expect(await listarCposPersona(3)).toEqual([])
    expect(clienteApi.obtener).toHaveBeenCalledWith('/personas/3/cpos')
  })

  it('lee y reemplaza las personas de un servicio', async () => {
    vi.mocked(clienteApi.obtener).mockResolvedValue([PERSONA])
    vi.mocked(clienteApi.actualizar).mockResolvedValue([PERSONA])

    expect(await listarPersonasServicio(5)).toEqual([PERSONA])
    expect(clienteApi.obtener).toHaveBeenCalledWith('/servicios/5/personas')
    expect(await asignarPersonasServicio(5, [3])).toEqual([PERSONA])
    expect(clienteApi.actualizar).toHaveBeenCalledWith('/servicios/5/personas', { personas: [3] })
  })
})
