import { beforeEach, describe, expect, it, vi } from 'vitest'

import { clienteApi } from '@/api/cliente'
import {
  actualizarServicio,
  crearServicio,
  eliminarServicio,
  listarServicios,
  obtenerServicio,
} from '@/api/servicios'

vi.mock('@/api/cliente', async (original) => ({
  ...(await original()),
  clienteApi: {
    obtener: vi.fn<(...args: unknown[]) => unknown>(),
    crear: vi.fn<(...args: unknown[]) => unknown>(),
    actualizar: vi.fn<(...args: unknown[]) => unknown>(),
    eliminar: vi.fn<(...args: unknown[]) => unknown>(),
  },
}))

const SERVICIO = { id: 7, cliente: 'Cliente A', nombre: 'Soporte' }

beforeEach(() => {
  vi.clearAllMocks()
})

describe('api de servicios', () => {
  it('lista los servicios', async () => {
    vi.mocked(clienteApi.obtener).mockResolvedValue([SERVICIO])

    expect(await listarServicios()).toEqual([SERVICIO])
    expect(clienteApi.obtener).toHaveBeenCalledWith('/servicios')
  })

  it('obtiene un servicio por id', async () => {
    vi.mocked(clienteApi.obtener).mockResolvedValue(SERVICIO)

    expect(await obtenerServicio(7)).toEqual(SERVICIO)
    expect(clienteApi.obtener).toHaveBeenCalledWith('/servicios/7')
  })

  it('crea un servicio con cliente y nombre', async () => {
    vi.mocked(clienteApi.crear).mockResolvedValue(SERVICIO)

    expect(await crearServicio({ cliente: 'Cliente A', nombre: 'Soporte' })).toEqual(SERVICIO)
    expect(clienteApi.crear).toHaveBeenCalledWith('/servicios', {
      cliente: 'Cliente A',
      nombre: 'Soporte',
    })
  })

  it('actualiza un servicio', async () => {
    vi.mocked(clienteApi.actualizar).mockResolvedValue(SERVICIO)

    expect(await actualizarServicio(7, { cliente: 'Cliente A', nombre: 'Soporte' })).toEqual(
      SERVICIO,
    )
    expect(clienteApi.actualizar).toHaveBeenCalledWith('/servicios/7', {
      cliente: 'Cliente A',
      nombre: 'Soporte',
    })
  })

  it('elimina un servicio', async () => {
    vi.mocked(clienteApi.eliminar).mockResolvedValue(undefined)

    await eliminarServicio(7)
    expect(clienteApi.eliminar).toHaveBeenCalledWith('/servicios/7')
  })
})
