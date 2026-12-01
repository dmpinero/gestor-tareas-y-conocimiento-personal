import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import BarraEstado from '../BarraEstado.vue'

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn<typeof fetch>())
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('BarraEstado', () => {
  it('muestra la versión con la que se construyó la aplicación, sin consultar GitHub', () => {
    vi.stubEnv('VITE_VERSION_APP', '1.74.0')

    const wrapper = mount(BarraEstado)

    expect(wrapper.text()).toBe('v1.74.0')
    expect(fetch).not.toHaveBeenCalled()
  })

  it('acepta la versión con la "v" de la etiqueta de la release', () => {
    vi.stubEnv('VITE_VERSION_APP', 'v1.74.0')

    expect(mount(BarraEstado).text()).toBe('v1.74.0')
  })

  it('un build sin versión (p. ej. en desarrollo) muestra "dev"', () => {
    vi.stubEnv('VITE_VERSION_APP', '')

    expect(mount(BarraEstado).text()).toBe('dev')
  })
})
