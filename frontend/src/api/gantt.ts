import { clienteApi } from '@/api/cliente'
import type {
  ContenidoGantt,
  DatosDiagramaGantt,
  DiagramaGanttDetalle,
  DiagramaGanttResumen,
} from '@/api/tipos'

const RUTA = '/gantt'

/** Diagramas por nombre, con su nº de tareas y el rango de fechas. */
export function listarDiagramas(): Promise<DiagramaGanttResumen[]> {
  return clienteApi.obtener<DiagramaGanttResumen[]>(RUTA)
}

/** Diagrama con sus tareas y enlaces. */
export function obtenerDiagrama(id: number): Promise<DiagramaGanttDetalle> {
  return clienteApi.obtener<DiagramaGanttDetalle>(`${RUTA}/${id}`)
}

export function crearDiagrama(datos: DatosDiagramaGantt): Promise<DiagramaGanttDetalle> {
  return clienteApi.crear<DiagramaGanttDetalle>(RUTA, datos)
}

/** Cambia el nombre y la descripción (no toca las tareas). */
export function actualizarDiagrama(
  id: number,
  datos: DatosDiagramaGantt,
): Promise<DiagramaGanttDetalle> {
  return clienteApi.actualizar<DiagramaGanttDetalle>(`${RUTA}/${id}`, datos)
}

/** Borra el diagrama con sus tareas y enlaces. */
export function eliminarDiagrama(id: number): Promise<void> {
  return clienteApi.eliminar<void>(`${RUTA}/${id}`)
}

/** Reemplaza todas las tareas y enlaces; devuelve el diagrama con los ids nuevos. */
export function guardarContenidoDiagrama(
  id: number,
  contenido: ContenidoGantt,
): Promise<DiagramaGanttDetalle> {
  return clienteApi.actualizar<DiagramaGanttDetalle>(`${RUTA}/${id}/contenido`, contenido)
}
