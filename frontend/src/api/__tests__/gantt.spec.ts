import { beforeEach, describe, expect, it, vi } from 'vitest'

import { clienteApi } from '@/api/cliente'
import {
  actualizarDiagrama,
  crearDiagrama,
  eliminarDiagrama,
  guardarContenidoDiagrama,
  listarDiagramas,
  obtenerDiagrama,
} from '@/api/gantt'
import type { ContenidoGantt, DiagramaGanttDetalle } from '@/api/tipos'

vi.mock('@/api/cliente', async (original) => ({
  ...(await original()),
  clienteApi: {
    obtener: vi.fn<(...args: unknown[]) => unknown>(),
    crear: vi.fn<(...args: unknown[]) => unknown>(),
    actualizar: vi.fn<(...args: unknown[]) => unknown>(),
    eliminar: vi.fn<(...args: unknown[]) => unknown>(),
  },
}))

const DIAGRAMA: DiagramaGanttDetalle = {
  id: 4,
  nombre: 'Migración',
  descripcion: null,
  actualizado: '2026-12-04T10:00:00',
  colores: { tarea: '#3b82f6', subtarea: '#0ea5e9', resumen: '#059669', hito: '#9333ea' },
  tareas: [],
  enlaces: [],
}

beforeEach(() => {
  vi.clearAllMocks()
})

describe('api de diagramas de Gantt', () => {
  it('lista, obtiene, crea, edita y borra diagramas', async () => {
    vi.mocked(clienteApi.obtener).mockResolvedValueOnce([]).mockResolvedValueOnce(DIAGRAMA)
    vi.mocked(clienteApi.crear).mockResolvedValue(DIAGRAMA)
    vi.mocked(clienteApi.actualizar).mockResolvedValue(DIAGRAMA)
    vi.mocked(clienteApi.eliminar).mockResolvedValue(undefined)
    const datos = { nombre: 'Migración', descripcion: 'Fase 1' }

    expect(await listarDiagramas()).toEqual([])
    expect(clienteApi.obtener).toHaveBeenCalledWith('/gantt')
    expect(await obtenerDiagrama(4)).toEqual(DIAGRAMA)
    expect(clienteApi.obtener).toHaveBeenCalledWith('/gantt/4')
    expect(await crearDiagrama(datos)).toEqual(DIAGRAMA)
    expect(clienteApi.crear).toHaveBeenCalledWith('/gantt', datos)
    expect(await actualizarDiagrama(4, datos)).toEqual(DIAGRAMA)
    expect(clienteApi.actualizar).toHaveBeenCalledWith('/gantt/4', datos)
    await eliminarDiagrama(4)
    expect(clienteApi.eliminar).toHaveBeenCalledWith('/gantt/4')
  })

  it('guarda el contenido completo con PUT /gantt/{id}/contenido', async () => {
    vi.mocked(clienteApi.actualizar).mockResolvedValue(DIAGRAMA)
    const contenido: ContenidoGantt = {
      tareas: [
        {
          clave: '1',
          texto: 'Análisis',
          inicio: '2026-12-07',
          fin: '2026-12-09',
          progreso: 0,
          tipo: 'tarea',
          padre: null,
        },
      ],
      enlaces: [],
    }

    expect(await guardarContenidoDiagrama(4, contenido)).toEqual(DIAGRAMA)
    expect(clienteApi.actualizar).toHaveBeenCalledWith('/gantt/4/contenido', contenido)
  })
})
