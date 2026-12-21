import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import PlantillaBarraGantt from '../PlantillaBarraGantt.vue'

// Contenido de cada barra cuando se muestra el % de avance: el nombre de la
// tarea seguido de su avance, con las mismas clases que el contenido por
// defecto de SVAR (dentro de la barra; fuera, en los hitos).
function montar(data: Record<string, unknown>) {
  return mount(PlantillaBarraGantt, { props: { data, api: {}, onaction: () => undefined } })
}

describe('PlantillaBarraGantt', () => {
  it('una tarea muestra su nombre y su % de avance dentro de la barra', () => {
    const barra = montar({ id: 1, text: 'Análisis', type: 'task', progress: 40 })

    expect(barra.classes()).toContain('wx-content')
    expect(barra.text()).toBe('Análisis · 40%')
    expect(barra.get('[data-avance]').text()).toBe('40%')
  })

  it('una tarea resumen también muestra su avance', () => {
    const barra = montar({ id: 2, text: 'Fase 1', type: 'summary', progress: 75 })

    expect(barra.get('[data-avance]').text()).toBe('75%')
  })

  it('redondea el avance y lo muestra como 0% si no tiene', () => {
    expect(montar({ id: 1, text: 'A', type: 'task', progress: 33.6 }).text()).toBe('A · 34%')
    expect(montar({ id: 1, text: 'A', type: 'task' }).text()).toBe('A · 0%')
  })

  it('un hito muestra solo su nombre, fuera de la barra', () => {
    const hito = montar({ id: 3, text: 'Entrega', type: 'milestone', progress: 0 })

    expect(hito.classes()).toContain('wx-text-out')
    expect(hito.text()).toBe('Entrega')
    expect(hito.find('[data-avance]').exists()).toBe(false)
  })
})
