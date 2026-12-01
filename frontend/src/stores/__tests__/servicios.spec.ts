import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ErrorApi } from '@/api/cliente'
import {
  actualizarServicio,
  crearServicio,
  eliminarServicio,
  listarServicios,
  obtenerServicio,
} from '@/api/servicios'
import type { Servicio } from '@/api/tipos'
import {
  ERROR_CLIENTE_LARGO,
  ERROR_CLIENTE_OBLIGATORIO,
  ERROR_NOMBRE_LARGO,
  ERROR_NOMBRE_OBLIGATORIO,
  useTiendaServicios,
  validarServicio,
} from '@/stores/servicios'

vi.mock('@/api/servicios', () => ({
  listarServicios: vi.fn<() => Promise<unknown>>(),
  obtenerServicio: vi.fn<(id: number) => Promise<unknown>>(),
  crearServicio: vi.fn<(datos: unknown) => Promise<unknown>>(),
  actualizarServicio: vi.fn<(id: number, datos: unknown) => Promise<unknown>>(),
  eliminarServicio: vi.fn<(id: number) => Promise<unknown>>(),
}))

const SERVICIOS: Servicio[] = [
  { id: 1, cliente: 'Acme', nombre: 'Hosting' },
  { id: 2, cliente: 'Zeta', nombre: 'Soporte' },
]

async function tiendaCargada(servicios: Servicio[] = SERVICIOS) {
  vi.mocked(listarServicios).mockResolvedValue(structuredClone(servicios))
  const tienda = useTiendaServicios()
  await tienda.cargar()
  return tienda
}

function ids(tienda: ReturnType<typeof useTiendaServicios>): number[] {
  return tienda.servicios.map((s) => s.id)
}

beforeEach(() => {
  setActivePinia(createPinia())
  vi.clearAllMocks()
})

describe('validarServicio', () => {
  it('recorta los espacios sobrantes', () => {
    expect(validarServicio({ cliente: '  Acme ', nombre: ' Hosting  ' })).toEqual({
      datos: { cliente: 'Acme', nombre: 'Hosting' },
    })
  })

  it('exige cliente y nombre', () => {
    expect(validarServicio({ cliente: '   ', nombre: '' })).toEqual({
      errores: { cliente: ERROR_CLIENTE_OBLIGATORIO, nombre: ERROR_NOMBRE_OBLIGATORIO },
    })
  })

  it('admite hasta 200 caracteres y rechaza más', () => {
    expect(validarServicio({ cliente: 'a'.repeat(200), nombre: 'b'.repeat(200) })).toEqual({
      datos: { cliente: 'a'.repeat(200), nombre: 'b'.repeat(200) },
    })
    expect(validarServicio({ cliente: 'a'.repeat(201), nombre: 'b'.repeat(201) })).toEqual({
      errores: { cliente: ERROR_CLIENTE_LARGO, nombre: ERROR_NOMBRE_LARGO },
    })
  })

  it('los mensajes son los esperados', () => {
    expect(ERROR_CLIENTE_OBLIGATORIO).toBe('El cliente es obligatorio.')
    expect(ERROR_NOMBRE_OBLIGATORIO).toBe('El nombre del servicio es obligatorio.')
    expect(ERROR_CLIENTE_LARGO).toBe('El cliente no puede superar los 200 caracteres.')
    expect(ERROR_NOMBRE_LARGO).toBe('El nombre del servicio no puede superar los 200 caracteres.')
  })
})

describe('useTiendaServicios', () => {
  it('carga la lista', async () => {
    const tienda = await tiendaCargada()

    expect(listarServicios).toHaveBeenCalledOnce()
    expect(tienda.servicios).toEqual(SERVICIOS)
    expect(tienda.cargando).toBe(false)
    expect(tienda.error).toBeNull()
  })

  it('si la carga falla guarda el error y deja la lista vacía', async () => {
    vi.mocked(listarServicios).mockRejectedValue(new ErrorApi(500, 'Caída'))
    const tienda = useTiendaServicios()

    await tienda.cargar()

    expect(tienda.servicios).toEqual([])
    expect(tienda.error).toBe('Caída')
    expect(tienda.cargando).toBe(false)
  })

  it('crear devuelve el servicio y lo coloca por cliente y nombre sin distinguir mayúsculas', async () => {
    const tienda = await tiendaCargada()
    const nuevo = { id: 3, cliente: 'acme', nombre: 'Backup' }
    vi.mocked(crearServicio).mockResolvedValue(nuevo)

    const creado = await tienda.crear({ cliente: 'acme', nombre: 'Backup' })

    expect(crearServicio).toHaveBeenCalledWith({ cliente: 'acme', nombre: 'Backup' })
    expect(creado).toEqual(nuevo)
    expect(ids(tienda)).toEqual([3, 1, 2])
    expect(tienda.error).toBeNull()
  })

  it('si crear falla (409) devuelve null, guarda el detalle y no cambia la lista', async () => {
    const tienda = await tiendaCargada()
    vi.mocked(crearServicio).mockRejectedValue(
      new ErrorApi(409, 'Ya existe un servicio con ese cliente y nombre.'),
    )

    expect(await tienda.crear({ cliente: 'Acme', nombre: 'Hosting' })).toBeNull()
    expect(tienda.error).toBe('Ya existe un servicio con ese cliente y nombre.')
    expect(tienda.servicios).toEqual(SERVICIOS)
  })

  it('actualizar sustituye el servicio y reordena', async () => {
    const tienda = await tiendaCargada()
    vi.mocked(actualizarServicio).mockResolvedValue({ id: 1, cliente: 'Zz', nombre: 'Hosting' })

    expect(await tienda.actualizar(1, { cliente: 'Zz', nombre: 'Hosting' })).toBe(true)
    expect(actualizarServicio).toHaveBeenCalledWith(1, { cliente: 'Zz', nombre: 'Hosting' })
    expect(ids(tienda)).toEqual([2, 1])
    expect(tienda.servicios[1]).toEqual({ id: 1, cliente: 'Zz', nombre: 'Hosting' })
  })

  it('si actualizar falla devuelve false, guarda el error y no cambia la lista', async () => {
    const tienda = await tiendaCargada()
    vi.mocked(actualizarServicio).mockRejectedValue(new ErrorApi(409, 'Duplicado'))

    expect(await tienda.actualizar(1, { cliente: 'Zeta', nombre: 'Soporte' })).toBe(false)
    expect(tienda.error).toBe('Duplicado')
    expect(tienda.servicios).toEqual(SERVICIOS)
  })

  it('eliminar lo quita de la lista', async () => {
    const tienda = await tiendaCargada()
    vi.mocked(eliminarServicio).mockResolvedValue(undefined)

    expect(await tienda.eliminar(1)).toBe(true)
    expect(eliminarServicio).toHaveBeenCalledWith(1)
    expect(ids(tienda)).toEqual([2])
  })

  it('si eliminar falla devuelve false y conserva la lista', async () => {
    const tienda = await tiendaCargada()
    vi.mocked(eliminarServicio).mockRejectedValue(new ErrorApi(500, 'Caída'))

    expect(await tienda.eliminar(1)).toBe(false)
    expect(tienda.error).toBe('Caída')
    expect(tienda.servicios).toEqual(SERVICIOS)
  })

  it('obtener trae el servicio y lo incorpora a la lista', async () => {
    const tienda = useTiendaServicios()
    vi.mocked(obtenerServicio).mockResolvedValue({ id: 5, cliente: 'Beta', nombre: 'Web' })

    expect(await tienda.obtener(5)).toEqual({ id: 5, cliente: 'Beta', nombre: 'Web' })
    expect(obtenerServicio).toHaveBeenCalledWith(5)
    expect(tienda.servicios).toEqual([{ id: 5, cliente: 'Beta', nombre: 'Web' }])
  })

  it('obtener devuelve null sin error si no existe (404)', async () => {
    const tienda = useTiendaServicios()
    vi.mocked(obtenerServicio).mockRejectedValue(new ErrorApi(404, 'No existe'))

    expect(await tienda.obtener(9)).toBeNull()
    expect(tienda.error).toBeNull()
  })

  it('obtener quita de la lista un servicio que ya no existe', async () => {
    const tienda = await tiendaCargada()
    vi.mocked(obtenerServicio).mockRejectedValue(new ErrorApi(404, 'No existe'))

    await tienda.obtener(1)

    expect(ids(tienda)).toEqual([2])
  })

  it('obtener guarda el error si la API falla por otro motivo', async () => {
    const tienda = useTiendaServicios()
    vi.mocked(obtenerServicio).mockRejectedValue(new ErrorApi(500, 'Caída'))

    expect(await tienda.obtener(9)).toBeNull()
    expect(tienda.error).toBe('Caída')
  })
})
