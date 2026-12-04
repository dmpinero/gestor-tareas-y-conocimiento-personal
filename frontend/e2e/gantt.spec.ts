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
