import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { afterEach, describe, expect, it } from 'vitest'

import OpcionesVistaGantt from '../OpcionesVistaGantt.vue'

// «Ver» del editor de Gantt: un desplegable con casillas para elegir qué se ve
// (% de avance y la línea de hoy) y la fecha de esa línea (vacía: hoy).
let contenedor: VueWrapper | undefined

async function montar(props: { avance?: boolean; hoy?: boolean; fechaHoy?: string } = {}) {
  contenedor = mount(OpcionesVistaGantt, {
    props: { avance: false, hoy: true, fechaHoy: '', ...props },
    attachTo: document.body,
  })
  await contenedor.get('button[data-testid="boton-ver-gantt"]').trigger('click')
  await flushPromises()
  return contenedor
}

function enDesplegable<T extends Element>(selector: string): T {
  const elemento = document.body.querySelector<T>(selector)
  if (!elemento) throw new Error(`No está ${selector}`)
  return elemento
}

afterEach(() => {
  contenedor?.unmount()
  contenedor = undefined
  document.body.innerHTML = ''
})

describe('OpcionesVistaGantt', () => {
  it('el botón «Ver» abre las opciones con su estado actual', async () => {
    const vista = await montar({ avance: true, hoy: false })

    expect(vista.get('button[data-testid="boton-ver-gantt"]').text()).toBe('Ver')
    expect(enDesplegable('label[for="gantt-ver-avance"]').textContent?.trim()).toBe('% de avance')
    expect(enDesplegable('label[for="gantt-ver-hoy"]').textContent?.trim()).toBe('Línea de hoy')
    expect(enDesplegable('#gantt-ver-avance').getAttribute('aria-checked')).toBe('true')
    expect(enDesplegable('#gantt-ver-hoy').getAttribute('aria-checked')).toBe('false')
  })

  it('las casillas cambian qué se ve', async () => {
    const vista = await montar({ avance: false, hoy: true })

    enDesplegable<HTMLButtonElement>('#gantt-ver-avance').click()
    enDesplegable<HTMLButtonElement>('#gantt-ver-hoy').click()
    await flushPromises()

    expect(vista.emitted('update:avance')).toEqual([[true]])
    expect(vista.emitted('update:hoy')).toEqual([[false]])
  })

  it('la fecha de la línea se puede cambiar y volver a hoy', async () => {
    const vista = await montar({ fechaHoy: '2027-01-15' })
    const fecha = enDesplegable<HTMLInputElement>('#gantt-fecha-hoy')
    expect(fecha.value).toBe('2027-01-15')

    fecha.value = '2026-12-01'
    fecha.dispatchEvent(new Event('input', { bubbles: true }))
    await flushPromises()
    expect(vista.emitted('update:fechaHoy')).toEqual([['2026-12-01']])

    const usarHoy = [...document.body.querySelectorAll('button')].find(
      (boton) => boton.textContent?.trim() === 'Usar hoy',
    )!
    usarHoy.click()
    await flushPromises()
    expect(vista.emitted('update:fechaHoy')![1]).toEqual([''])
  })

  it('sin línea de hoy la fecha no se puede editar; con la fecha de hoy, «Usar hoy» no hace falta', async () => {
    await montar({ hoy: false, fechaHoy: '' })

    expect(enDesplegable<HTMLInputElement>('#gantt-fecha-hoy').disabled).toBe(true)
    const usarHoy = [...document.body.querySelectorAll('button')].find(
      (boton) => boton.textContent?.trim() === 'Usar hoy',
    )!
    expect(usarHoy.disabled).toBe(true)
  })
})
