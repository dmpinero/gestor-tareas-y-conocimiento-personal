import { test, expect, type APIRequestContext } from './base'

// Diagramas de Gantt propios (Configuración › Gantt): crea un diagrama desde el
// listado, lo abre, le añade dos tareas (la primera desde el estado vacío y la
// segunda con la barra de herramientas de SVAR), guarda, recarga y comprueba
// que siguen ahí, y por último lo borra desde el listado. El nombre es único por
// ejecución y el diagrama se borra por la API al terminar aunque el test falle.

interface DiagramaApi {
  id: number
  nombre: string
  num_tareas: number
}

async function buscar(request: APIRequestContext, nombre: string): Promise<DiagramaApi | null> {
  const respuesta = await request.get('/api/v1/gantt')
  if (!respuesta.ok()) return null
  const diagramas = (await respuesta.json()) as DiagramaApi[]
  return diagramas.find((diagrama) => diagrama.nombre === nombre) ?? null
}

async function borrarSiExiste(request: APIRequestContext, nombre: string): Promise<void> {
  const restante = await buscar(request, nombre)
  if (restante) await request.delete(`/api/v1/gantt/${restante.id}`)
}

test('crear un diagrama, añadirle tareas, guardarlas y borrarlo', async ({ page, request }) => {
  const nombre = `Gantt e2e ${Date.now()}`

  try {
    await page.goto('/')
    await page.getByRole('link', { name: 'Gantt', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'Gantt', level: 2 })).toBeVisible()

    // Alta desde el listado.
    await page.getByTestId('nuevo-diagrama').click()
    const formulario = page.getByRole('form', { name: 'Crear diagrama' })
    await formulario.getByLabel('Nombre').fill(nombre)
    await formulario.getByLabel('Descripción').fill('Diagrama de prueba')
    await formulario.getByRole('button', { name: 'Crear diagrama' }).click()
    const fila = page.locator('tr[data-diagrama]', { hasText: nombre })
    await expect(fila).toContainText('Diagrama de prueba')

    // Editor: diagrama vacío, primera tarea y otra con la barra de herramientas.
    await fila.getByRole('link', { name: nombre }).click()
    await expect(page.getByRole('heading', { name: nombre, level: 2 })).toBeVisible()
    await expect(page.getByText('Este diagrama todavía no tiene tareas.')).toBeVisible()
    const lienzo = page.getByTestId('lienzo-gantt')
    await page.getByTestId('primera-tarea').click()
    await expect(page.getByTestId('cambios-sin-guardar')).toBeVisible()
    await lienzo.getByRole('button', { name: 'Nueva tarea' }).click()
    await expect(page.getByText('Este diagrama todavía no tiene tareas.')).toBeHidden()

    await page.getByTestId('guardar-gantt').click()
    await expect(page.getByText('Cambios guardados.')).toBeVisible()
    await expect(page.getByTestId('cambios-sin-guardar')).toBeHidden()
    await expect.poll(async () => (await buscar(request, nombre))?.num_tareas).toBe(2)

    // Tras recargar, las tareas siguen en el diagrama y no hay cambios pendientes.
    await page.reload()
    await expect(page.getByRole('heading', { name: nombre, level: 2 })).toBeVisible()
    await expect(lienzo.getByText('Nueva tarea').first()).toBeVisible()
    await expect(page.getByText('Este diagrama todavía no tiene tareas.')).toBeHidden()
    await expect(page.getByTestId('cambios-sin-guardar')).toBeHidden()

    // Borrado desde el listado, con confirmación.
    await page.getByRole('link', { name: 'Gantt', exact: true }).first().click()
    await page.getByRole('button', { name: `Eliminar ${nombre}` }).click()
    await page.getByRole('alertdialog').getByRole('button', { name: 'Eliminar' }).click()
    await expect(page.locator('tr[data-diagrama]', { hasText: nombre })).toHaveCount(0)
    expect(await buscar(request, nombre)).toBeNull()
  } finally {
    await borrarSiExiste(request, nombre)
  }
})

test('los colores de tareas, subtareas, tareas resumen e hitos se aplican y se guardan', async ({
  page,
  request,
}) => {
  const nombre = `Gantt colores e2e ${Date.now()}`
  const fondo = (selector: string) =>
    page
      .locator(selector)
      .first()
      .evaluate((elemento) => getComputedStyle(elemento).backgroundColor)

  try {
    const creado = await request.post('/api/v1/gantt', { data: { nombre } })
    const { id } = (await creado.json()) as { id: number }
    const dia = { inicio: '2026-12-07', fin: '2026-12-09', progreso: 0 }
    const guardado = await request.put(`/api/v1/gantt/${id}/contenido`, {
      data: {
        tareas: [
          { clave: 'fase', texto: 'Fase', tipo: 'resumen', padre: null, ...dia },
          { clave: 'hija', texto: 'Hija', tipo: 'tarea', padre: 'fase', ...dia },
          { clave: 'suelta', texto: 'Suelta', tipo: 'tarea', padre: null, ...dia },
          { ...dia, clave: 'hito', texto: 'Hito', tipo: 'hito', padre: null, fin: dia.inicio },
        ],
        enlaces: [],
        colores: { tarea: '#ff0000', subtarea: '#00ff00', resumen: '#0000ff', hito: '#ffff00' },
      },
    })
    expect(guardado.ok()).toBe(true)

    await page.goto(`/gantt/${id}`)
    await expect(page.getByRole('heading', { name: nombre, level: 2 })).toBeVisible()
    const lienzo = page.getByTestId('lienzo-gantt')
    await expect(lienzo.locator('.wx-bar')).toHaveCount(4)
    expect(await fondo('.wx-bar.wx-summary')).toBe('rgb(0, 0, 255)')
    expect(await fondo('.wx-bar.wx-milestone .wx-content')).toBe('rgb(255, 255, 0)')
    const tareas = lienzo.locator('.wx-bar.wx-task')
    const colores = await tareas.evaluateAll((barras) =>
      barras.map((barra) => getComputedStyle(barra).backgroundColor).sort(),
    )
    expect(colores).toEqual(['rgb(0, 255, 0)', 'rgb(255, 0, 0)'])

    // Cambiar un color desde «Colores» repinta al momento y se guarda.
    await page.getByTestId('boton-colores').click()
    await page.getByLabel('Color de las tareas resumen').fill('#ff00ff')
    expect(await fondo('.wx-bar.wx-summary')).toBe('rgb(255, 0, 255)')
    await expect(page.getByTestId('cambios-sin-guardar')).toBeVisible()
    await page.getByTestId('guardar-gantt').click()
    await expect(page.getByText('Cambios guardados.')).toBeVisible()

    await page.reload()
    await expect(lienzo.locator('.wx-bar')).toHaveCount(4)
    expect(await fondo('.wx-bar.wx-summary')).toBe('rgb(255, 0, 255)')
    await expect(page.getByTestId('cambios-sin-guardar')).toBeHidden()
  } finally {
    await borrarSiExiste(request, nombre)
  }
})
