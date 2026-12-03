import { beforeEach, describe, expect, it, vi } from 'vitest'

import { clienteApi } from '@/api/cliente'
import {
  actualizarConsumo,
  actualizarConsumoPendiente,
  actualizarCpo,
  asignarConsumoPendiente,
  crearConsumo,
  crearConsumoPendiente,
  crearCpo,
  eliminarConsumo,
  eliminarConsumoPendiente,
  eliminarCpo,
  listarConsumosPendientes,
  listarCpos,
  listarCposServicio,
  obtenerCpo,
} from '@/api/cpos'

vi.mock('@/api/cliente', async (original) => ({
  ...(await original()),
  clienteApi: {
    obtener: vi.fn<(...args: unknown[]) => unknown>(),
    crear: vi.fn<(...args: unknown[]) => unknown>(),
    actualizar: vi.fn<(...args: unknown[]) => unknown>(),
    eliminar: vi.fn<(...args: unknown[]) => unknown>(),
  },
}))

const CPO = { id: 9, codigo: 'CPO-1' }

beforeEach(() => {
  vi.clearAllMocks()
  vi.mocked(clienteApi.obtener).mockResolvedValue(CPO)
  vi.mocked(clienteApi.crear).mockResolvedValue(CPO)
  vi.mocked(clienteApi.actualizar).mockResolvedValue(CPO)
  vi.mocked(clienteApi.eliminar).mockResolvedValue(CPO)
})

describe('api de CPOs', () => {
  it('lista todas las CPOs y las de un servicio', async () => {
    await listarCpos()
    expect(clienteApi.obtener).toHaveBeenCalledWith('/cpos')
    await listarCposServicio(5)
    expect(clienteApi.obtener).toHaveBeenCalledWith('/servicios/5/cpos')
  })

  it('obtiene, crea, edita y borra una CPO', async () => {
    expect(await obtenerCpo(9)).toEqual(CPO)
    expect(clienteApi.obtener).toHaveBeenCalledWith('/cpos/9')
    const economico = { descripcion: null, tarifa: 45.5, facturado: 0, observaciones: null }
    const alta = { codigo: 'CPO-1', horas: 10, servicio_id: 5, personas: [1], ...economico }
    await crearCpo(alta)
    expect(clienteApi.crear).toHaveBeenCalledWith('/cpos', alta)
    const edicion = { codigo: 'CPO-2', horas: 20, personas: [1, 2], ...economico }
    await actualizarCpo(9, edicion)
    expect(clienteApi.actualizar).toHaveBeenCalledWith('/cpos/9', edicion)
    await eliminarCpo(9)
    expect(clienteApi.eliminar).toHaveBeenCalledWith('/cpos/9')
  })

  it('crea, edita y borra consumos; todas devuelven la CPO', async () => {
    const datos = { persona_id: 1, mes: '2026-11', horas: 4.5 }
    expect(await crearConsumo(9, datos)).toEqual(CPO)
    expect(clienteApi.crear).toHaveBeenCalledWith('/cpos/9/consumos', datos)
    expect(await actualizarConsumo(9, 4, 6)).toEqual(CPO)
    expect(clienteApi.actualizar).toHaveBeenCalledWith('/cpos/9/consumos/4', { horas: 6 })
    expect(await eliminarConsumo(9, 4)).toEqual(CPO)
    expect(clienteApi.eliminar).toHaveBeenCalledWith('/cpos/9/consumos/4')
  })
})

describe('api de horas pendientes de CPO', () => {
  it('lista, crea, edita y borra los pendientes de un servicio', async () => {
    vi.mocked(clienteApi.obtener).mockResolvedValue([])
    expect(await listarConsumosPendientes(5)).toEqual([])
    expect(clienteApi.obtener).toHaveBeenCalledWith('/servicios/5/consumos-pendientes')
    const datos = { persona_id: 1, mes: '2026-11', horas: 2 }
    await crearConsumoPendiente(5, datos)
    expect(clienteApi.crear).toHaveBeenCalledWith('/servicios/5/consumos-pendientes', datos)
    await actualizarConsumoPendiente(5, 21, 3)
    expect(clienteApi.actualizar).toHaveBeenCalledWith('/servicios/5/consumos-pendientes/21', {
      horas: 3,
    })
    await eliminarConsumoPendiente(5, 21)
    expect(clienteApi.eliminar).toHaveBeenCalledWith('/servicios/5/consumos-pendientes/21')
  })

  it('asigna un pendiente a una CPO y devuelve la CPO', async () => {
    expect(await asignarConsumoPendiente(5, 21, 9)).toEqual(CPO)
    expect(clienteApi.crear).toHaveBeenCalledWith('/servicios/5/consumos-pendientes/21/asignar', {
      cpo_id: 9,
    })
  })
})
