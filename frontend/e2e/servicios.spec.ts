import { test, expect, type APIRequestContext, type Page } from './base'

// Crea un servicio desde la página de la sección, lo ve en la barra lateral,
// abre su página, lo edita y lo borra. Los nombres son únicos por ejecución y el
// servicio se borra por la API al terminar, aunque el test falle a medias.

interface ServicioApi {
  id: number
  cliente: string
  nombre: string
}

async function borrarServicios(
  request: APIRequestContext,
  clientes: readonly string[],
): Promise<void> {
  const respuesta = await request.get('/api/v1/servicios')
  if (!respuesta.ok()) return
  const servicios = (await respuesta.json()) as ServicioApi[]
  for (const servicio of servicios.filter((s) => clientes.includes(s.cliente))) {
    await request.delete(`/api/v1/servicios/${servicio.id}`)
  }
}

/** Expande la barra lateral (arranca colapsada y así oculta los subapartados). */
async function expandirBarra(page: Page): Promise<void> {
  const expandir = page.getByRole('button', { name: 'Expandir panel de navegación' })
  if (await expandir.isVisible()) await expandir.click()
  await expect(page.getByRole('button', { name: 'Contraer panel de navegación' })).toBeVisible()
}

test('crea, edita y borra un servicio, que aparece en la barra lateral', async ({
  page,
  request,
}) => {
  const marca = Date.now()
  const cliente = `Cliente e2e ${marca}`
  const nombre = `Servicio e2e ${marca}`
  const clienteEditado = `Cliente editado ${marca}`
  const nombreEditado = `Servicio editado ${marca}`
  const etiqueta = `${cliente} – ${nombre}`
  const etiquetaEditada = `${clienteEditado} – ${nombreEditado}`
  const barra = page.locator('[data-sidebar="sidebar"]')

  try {
    await page.goto('/')
    await expandirBarra(page)
    await barra.getByRole('link', { name: 'Servicios', exact: true }).click()
    await expect(page).toHaveURL(/\/servicios$/)
    await expect(page.getByRole('heading', { name: 'Servicios', level: 2 })).toBeVisible()

    // Alta: sin datos muestra los errores; con datos aparece en la lista y en
    // la barra sin recargar.
    const nuevo = page.getByRole('button', { name: 'Nuevo servicio' })
    const alta = page.getByRole('form', { name: 'Crear servicio' })
    await nuevo.click()
    await alta.getByRole('button', { name: 'Crear servicio' }).click()
    await expect(page.getByText('El cliente es obligatorio.')).toBeVisible()
    await expect(page.getByText('El nombre del servicio es obligatorio.')).toBeVisible()

    await alta.getByLabel('Cliente').fill(`  ${cliente} `)
    await alta.getByLabel('Nombre del servicio').fill(nombre)
    await alta.getByRole('button', { name: 'Crear servicio' }).click()
    await expect(alta).toBeHidden()
    // En la tabla, cliente y servicio van en columnas separadas.
    const fila = page.getByRole('table', { name: 'Servicios' }).getByRole('row', { name: nombre })
    await expect(fila).toContainText(cliente)
    await expect(barra.getByRole('link', { name: etiqueta })).toBeVisible()

    // Duplicado: la API responde 409 y se muestra su mensaje.
    await nuevo.click()
    await alta.getByLabel('Cliente').fill(cliente)
    await alta.getByLabel('Nombre del servicio').fill(nombre)
    await alta.getByRole('button', { name: 'Crear servicio' }).click()
    await expect(page.getByText('Ya existe un servicio con ese cliente y nombre.')).toBeVisible()
    // El error deja la modal abierta; se cierra para seguir.
    await alta.getByRole('button', { name: 'Cancelar' }).click()
    await expect(alta).toBeHidden()

    // Página del servicio, desde la barra lateral.
    await barra.getByRole('link', { name: etiqueta }).click()
    await expect(page).toHaveURL(/\/servicios\/\d+$/)
    await expect(page.getByRole('heading', { name: etiqueta })).toBeVisible()
    await expect(barra.getByRole('link', { name: etiqueta })).toHaveAttribute(
      'aria-current',
      'page',
    )

    // Editar.
    await page.getByRole('button', { name: 'Editar' }).click()
    const edicion = page.getByRole('form', { name: 'Editar servicio' })
    await edicion.getByLabel('Cliente').fill(clienteEditado)
    await edicion.getByLabel('Nombre del servicio').fill(nombreEditado)
    await edicion.getByRole('button', { name: 'Guardar' }).click()
    await expect(page.getByRole('heading', { name: etiquetaEditada })).toBeVisible()
    await expect(barra.getByRole('link', { name: etiquetaEditada })).toBeVisible()
    await expect(barra.getByRole('link', { name: etiqueta })).toHaveCount(0)

    // Borrar, con confirmación: vuelve a la sección y desaparece de la barra.
    await page.getByRole('button', { name: 'Borrar' }).click()
    const confirmacion = page.getByRole('alertdialog')
    await expect(confirmacion).toContainText(`¿Borrar el servicio ${etiquetaEditada}?`)
    await confirmacion.getByRole('button', { name: 'Borrar' }).click()
    await expect(page).toHaveURL(/\/servicios$/)
    await expect(barra.getByRole('link', { name: etiquetaEditada })).toHaveCount(0)
    await expect(page.getByRole('main').last()).not.toContainText(etiquetaEditada)
  } finally {
    await borrarServicios(request, [cliente, clienteEditado])
  }
})

test('un servicio inexistente muestra «Servicio no encontrado»', async ({ page }) => {
  await page.goto('/servicios/999999999')
  await expect(page.getByRole('heading', { name: 'Servicio no encontrado' })).toBeVisible()
})
