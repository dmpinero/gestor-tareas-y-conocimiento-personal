import { describe, expect, it } from 'vitest'

import { crearLocaleGantt, PALABRAS_GANTT_ES } from '@/lib/localeGantt'

describe('crearLocaleGantt', () => {
  it('traduce los textos de SVAR al español y deja tal cual los que no conoce', () => {
    const locale = crearLocaleGantt()

    expect(locale.getGroup('gantt')('New task')).toBe('Nueva tarea')
    expect(locale.getGroup('gantt')('Summary task')).toBe('Tarea resumen')
    expect(locale.getGroup('core')('cancel')).toBe('Cancelar')
    expect(locale.getGroup('editor')('This field is required')).toBe('Este campo es obligatorio')
    expect(locale.getGroup('gantt')('Texto inexistente')).toBe('Texto inexistente')
    expect(locale.getGroup('grupo-inexistente')('Hola')).toBe('Hola')
  })

  it('tiene calendario español con la semana empezando en lunes', () => {
    const { calendar, formats } = crearLocaleGantt().getRaw() as typeof PALABRAS_GANTT_ES

    expect(calendar.monthFull[0]).toBe('enero')
    expect(calendar.dayShort[1]).toBe('lun')
    expect(calendar.weekStart).toBe(1)
    expect(formats.dateFormat).toBe('%d/%m/%Y')
  })

  it('al extender con los textos en inglés de SVAR (opcionales) gana el español', () => {
    const extendido = crearLocaleGantt().extend(
      { gantt: { 'New task': 'New task', Extra: 'Extra' } },
      true,
    )

    expect(extendido.getGroup('gantt')('New task')).toBe('Nueva tarea')
    expect(extendido.getGroup('gantt')('Extra')).toBe('Extra')
    const forzado = crearLocaleGantt().extend({ gantt: { 'New task': 'Otra' } })
    expect(forzado.getGroup('gantt')('New task')).toBe('Otra')
  })
})
