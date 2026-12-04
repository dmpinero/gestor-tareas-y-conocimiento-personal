import { describe, expect, it } from 'vitest'

import type { EnlaceGantt, TareaGantt } from '@/api/tipos'
import {
  aContenido,
  aEnlacesSvar,
  aTareasSvar,
  claseFinDeSemana,
  COLORES_GANTT_POR_DEFECTO,
  cssSubtareas,
  idsBarrasSubtarea,
  ERROR_TAREA_SIN_NOMBRE,
  fechaATexto,
  firmaContenido,
  formatearDia,
  formatearFechaSvar,
  textoAFecha,
  validarContenido,
  validarDiagrama,
  variablesColores,
} from '@/lib/gantt'

const TAREAS: TareaGantt[] = [
  {
    id: 10,
    texto: 'Fase 1',
    inicio: '2026-12-07',
    fin: '2026-12-11',
    progreso: 40,
    tipo: 'resumen',
    padre: null,
  },
  {
    id: 11,
    texto: 'Análisis',
    inicio: '2026-12-07',
    fin: '2026-12-07',
    progreso: 100,
    tipo: 'tarea',
    padre: 10,
  },
  {
    id: 12,
    texto: 'Entrega',
    inicio: '2026-12-11',
    fin: '2026-12-11',
    progreso: 0,
    tipo: 'hito',
    padre: 10,
  },
]

const ENLACES: EnlaceGantt[] = [
  { id: 1, origen: 11, destino: 12, tipo: 'fin_inicio' },
  { id: 2, origen: 11, destino: 12, tipo: 'inicio_inicio' },
  { id: 3, origen: 10, destino: 12, tipo: 'fin_fin' },
  { id: 4, origen: 12, destino: 11, tipo: 'inicio_fin' },
]

describe('fechas de día', () => {
  it('lee "YYYY-MM-DD" como medianoche local y lo vuelve a escribir igual', () => {
    const fecha = textoAFecha('2026-02-28')

    expect([fecha.getFullYear(), fecha.getMonth(), fecha.getDate(), fecha.getHours()]).toEqual([
      2026, 1, 28, 0,
    ])
    expect(fechaATexto(fecha)).toBe('2026-02-28')
    expect(fechaATexto(new Date(2026, 0, 5, 23, 59))).toBe('2026-01-05')
  })

  it('formatea un día como dd/mm/aaaa, y «—» si no hay', () => {
    expect(formatearDia('2026-12-04')).toBe('04/12/2026')
    expect(formatearDia(null)).toBe('—')
  })

  it('formatea un Date como dd/mm/aaaa, y vacío si no hay', () => {
    expect(formatearFechaSvar(new Date(2026, 0, 5))).toBe('05/01/2026')
    expect(formatearFechaSvar(null)).toBe('')
  })
})

describe('aTareasSvar', () => {
  it('convierte las tareas con fin exclusivo, tipos de SVAR y padre 0 en el primer nivel', () => {
    const tareas = aTareasSvar(TAREAS)

    expect(tareas.map((t) => [t.id, t.text, t.type, t.parent, t.progress, t.open])).toEqual([
      [10, 'Fase 1', 'summary', 0, 40, true],
      [11, 'Análisis', 'task', 10, 100, true],
      [12, 'Entrega', 'milestone', 10, 0, true],
    ])
    // Una tarea de un día (inicio == fin) ocupa un día entero en SVAR.
    expect(fechaATexto(tareas[1]!.start!)).toBe('2026-12-07')
    expect(fechaATexto(tareas[1]!.end!)).toBe('2026-12-08')
    expect(fechaATexto(tareas[0]!.end!)).toBe('2026-12-12')
    // El hito empieza y termina el mismo día.
    expect(fechaATexto(tareas[2]!.start!)).toBe('2026-12-11')
    expect(fechaATexto(tareas[2]!.end!)).toBe('2026-12-11')
  })
})

describe('aEnlacesSvar', () => {
  it('convierte los cuatro tipos de enlace', () => {
    expect(aEnlacesSvar(ENLACES)).toEqual([
      { id: 1, source: 11, target: 12, type: 'e2s' },
      { id: 2, source: 11, target: 12, type: 's2s' },
      { id: 3, source: 10, target: 12, type: 'e2e' },
      { id: 4, source: 12, target: 11, type: 's2e' },
    ])
  })
})

describe('aContenido', () => {
  it('vuelve al cuerpo del PUT con los ids de SVAR como claves y el fin incluido', () => {
    const contenido = aContenido(aTareasSvar(TAREAS), aEnlacesSvar(ENLACES))

    expect(contenido).toEqual({
      tareas: [
        {
          clave: '10',
          texto: 'Fase 1',
          inicio: '2026-12-07',
          fin: '2026-12-11',
          progreso: 40,
          tipo: 'resumen',
          padre: null,
        },
        {
          clave: '11',
          texto: 'Análisis',
          inicio: '2026-12-07',
          fin: '2026-12-07',
          progreso: 100,
          tipo: 'tarea',
          padre: '10',
        },
        {
          clave: '12',
          texto: 'Entrega',
          inicio: '2026-12-11',
          fin: '2026-12-11',
          progreso: 0,
          tipo: 'hito',
          padre: '10',
        },
      ],
      enlaces: [
        { origen: '11', destino: '12', tipo: 'fin_inicio' },
        { origen: '11', destino: '12', tipo: 'inicio_inicio' },
        { origen: '10', destino: '12', tipo: 'fin_fin' },
        { origen: '12', destino: '11', tipo: 'inicio_fin' },
      ],
    })
  })

  it('normaliza lo que deja SVAR: ids temporales, texto, progreso, hitos y fechas que faltan', () => {
    const contenido = aContenido(
      [
        {
          id: 'temp://1',
          text: '  Nueva  ',
          start: new Date(2026, 11, 7),
          end: new Date(2026, 11, 7),
          progress: 33.6,
          type: 'task',
          parent: 0,
        },
        {
          id: 'temp://2',
          text: 'Hito',
          start: new Date(2026, 11, 9),
          end: new Date(2026, 11, 10),
          progress: 150,
          type: 'milestone',
          parent: 'temp://1',
        },
        { id: 7, text: 'Sin fin', start: new Date(2026, 11, 1), progress: -5, parent: undefined },
      ],
      [],
    )

    expect(contenido.tareas).toEqual([
      // fin exclusivo igual al inicio: se guarda como tarea de un día.
      {
        clave: 'temp://1',
        texto: 'Nueva',
        inicio: '2026-12-07',
        fin: '2026-12-07',
        progreso: 34,
        tipo: 'tarea',
        padre: null,
      },
      {
        clave: 'temp://2',
        texto: 'Hito',
        inicio: '2026-12-09',
        fin: '2026-12-09',
        progreso: 100,
        tipo: 'hito',
        padre: 'temp://1',
      },
      {
        clave: '7',
        texto: 'Sin fin',
        inicio: '2026-12-01',
        fin: '2026-12-01',
        progreso: 0,
        tipo: 'tarea',
        padre: null,
      },
    ])
  })

  it('la firma no cambia si el contenido es el mismo y sí si cambia algo', () => {
    const base = aContenido(aTareasSvar(TAREAS), aEnlacesSvar(ENLACES))
    const igual = aContenido(aTareasSvar(TAREAS), aEnlacesSvar(ENLACES))
    const distinto = aContenido(aTareasSvar(TAREAS), aEnlacesSvar(ENLACES.slice(1)))

    expect(firmaContenido(igual)).toBe(firmaContenido(base))
    expect(firmaContenido(distinto)).not.toBe(firmaContenido(base))
  })
})

describe('validarContenido', () => {
  it('exige nombre en todas las tareas', () => {
    const conVacia = aContenido(
      [{ id: 1, text: '   ', start: new Date(2026, 0, 1), end: new Date(2026, 0, 2), parent: 0 }],
      [],
    )

    expect(validarContenido(conVacia)).toBe(ERROR_TAREA_SIN_NOMBRE)
    expect(validarContenido(aContenido(aTareasSvar(TAREAS), []))).toBeNull()
  })
})

describe('validarDiagrama', () => {
  it('recorta el nombre y deja la descripción vacía en null', () => {
    expect(validarDiagrama({ nombre: '  Plan  ', descripcion: '   ' })).toEqual({
      datos: { nombre: 'Plan', descripcion: null },
    })
    expect(validarDiagrama({ nombre: 'Plan', descripcion: ' Fase 1 ' })).toEqual({
      datos: { nombre: 'Plan', descripcion: 'Fase 1' },
    })
  })

  it('valida el nombre obligatorio y los límites', () => {
    expect(validarDiagrama({ nombre: ' ', descripcion: '' })).toEqual({
      errores: { nombre: 'El nombre es obligatorio.' },
    })
    expect(validarDiagrama({ nombre: 'a'.repeat(201), descripcion: 'b'.repeat(1001) })).toEqual({
      errores: {
        nombre: 'El nombre no puede superar los 200 caracteres.',
        descripcion: 'La descripción no puede superar los 1000 caracteres.',
      },
    })
  })
})

describe('claseFinDeSemana', () => {
  it('resalta sábados y domingos en la escala de días', () => {
    expect(claseFinDeSemana(new Date(2026, 11, 5), 'day')).toBe('wx-weekend') // sábado
    expect(claseFinDeSemana(new Date(2026, 11, 6), 'day')).toBe('wx-weekend') // domingo
    expect(claseFinDeSemana(new Date(2026, 11, 7), 'day')).toBe('') // lunes
    expect(claseFinDeSemana(new Date(2026, 11, 5), 'week')).toBe('')
  })
})

describe('colores del diagrama', () => {
  it('los colores por defecto son los de la API', () => {
    expect(COLORES_GANTT_POR_DEFECTO).toEqual({
      tarea: '#3b82f6',
      subtarea: '#0ea5e9',
      resumen: '#059669',
      hito: '#9333ea',
    })
  })

  it('variablesColores da una variable CSS por tipo', () => {
    expect(
      variablesColores({
        tarea: '#111111',
        subtarea: '#222222',
        resumen: '#333333',
        hito: '#444444',
      }),
    ).toEqual({
      '--gantt-color-tarea': '#111111',
      '--gantt-color-subtarea': '#222222',
      '--gantt-color-resumen': '#333333',
      '--gantt-color-hito': '#444444',
    })
  })

  it('idsBarrasSubtarea devuelve el data-task-id de las tareas con padre (no resúmenes ni hitos)', () => {
    const tareas = [
      { id: 1, type: 'summary', parent: 0 },
      { id: 2, type: 'task', parent: 1 },
      { id: 'temp://3', type: 'task', parent: 1 },
      { id: 4, type: 'milestone', parent: 1 },
      { id: 5, type: 'summary', parent: 1 },
      { id: 6, type: 'task', parent: 0 },
      { id: 7, type: 'task' },
    ]
    // SVAR antepone «:» a los ids de texto en el atributo data-task-id.
    expect(idsBarrasSubtarea(tareas)).toEqual(['2', ':temp://3'])
  })

  it('cssSubtareas pinta esas barras con el color de las subtareas', () => {
    expect(cssSubtareas([])).toBe('')
    const css = cssSubtareas(['2', ':temp://"x"'])
    expect(css).toContain('.lienzo-gantt .wx-bar.wx-task[data-task-id="2"]')
    expect(css).toContain('[data-task-id=":temp://\\"x\\""]')
    expect(css).toContain('--wx-gantt-task-color: var(--gantt-color-subtarea)')
  })
})
