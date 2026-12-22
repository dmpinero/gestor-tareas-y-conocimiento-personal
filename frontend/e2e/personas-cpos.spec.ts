import { test, expect, type APIRequestContext } from './base'

// Flujo principal de personas y CPOs: crea una persona, la asocia a un servicio,
// crea una CPO de 10 horas, le carga en la matriz consumos que la exceden (se
// marca «Excedida») y lo ve en el detalle de la persona y en la sección «CPOs». Los
// nombres son únicos por ejecución y todo se borra por la API al terminar,
// aunque el test falle a medias (CPOs, después el servicio y por último la
// persona, que no se puede borrar mientras esté en uso).

interface ConIdApi {
  id: number
}

async function limpiar(
  request: APIRequestContext,
  datos: { codigo: string; idServicio: number | null; persona: string },
): Promise<void> {
  const cpos = await request.get('/api/v1/cpos')
  if (cpos.ok()) {
    for (const cpo of (await cpos.json()) as (ConIdApi & { codigo: string })[]) {
      if (cpo.codigo === datos.codigo) await request.delete(`/api/v1/cpos/${cpo.id}`)
    }
  }
  if (datos.idServicio !== null) await request.delete(`/api/v1/servicios/${datos.idServicio}`)
  const personas = await request.get('/api/v1/personas')
  if (personas.ok()) {
    for (const persona of (await personas.json()) as (ConIdApi & { nombre: string })[]) {
      if (persona.nombre === datos.persona) await request.delete(`/api/v1/personas/${persona.id}`)
    }
  }
}

test('persona asociada a un servicio consume una CPO hasta excederla', async ({
  page,
  request,
}) => {
  const marca = Date.now()
  const persona = `Persona e2e ${marca}`
  const codigo = `CPO-e2e-${marca}`
  const servicio = { cliente: `Cliente e2e ${marca}`, nombre: `Servicio CPO ${marca}` }
  let idServicio: number | null = null
  const anio = new Date().getFullYear()

  try {
    const creado = await request.post('/api/v1/servicios', { data: servicio })
    expect(creado.status()).toBe(201)
    idServicio = ((await creado.json()) as ConIdApi).id

    // Alta de la persona en la sección «Personas».
    await page.goto('/personas')
    await expect(page.getByRole('heading', { name: 'Personas', level: 2 })).toBeVisible()
    await page.getByRole('button', { name: 'Nueva persona' }).click()
    const alta = page.getByRole('form', { name: 'Crear persona' })
    await alta.getByLabel('Nombre y apellidos').fill(`  ${persona} `)
    await alta.getByRole('button', { name: 'Crear persona' }).click()
    await expect(alta).toBeHidden()
    // Con el buscador de la tabla, aunque haya muchas personas.
    await page.getByRole('searchbox', { name: 'Buscar personas' }).fill(persona)
    await expect(page.getByRole('table', { name: 'Personas' })).toContainText(persona)

    // Asociarla al servicio.
    await page.goto(`/servicios/${idServicio}`)
    await page.getByRole('button', { name: 'Elegir personas' }).click()
    const eleccion = page.getByRole('form', { name: 'Elegir personas del servicio' })
    await eleccion.getByLabel(persona).check()
    await eleccion.getByRole('button', { name: 'Guardar personas' }).click()
    await expect(page.getByRole('list', { name: 'Personas del servicio' })).toContainText(persona)

    // Crear la CPO de 10 horas con esa persona.
    await page.getByRole('button', { name: 'Nueva CPO' }).click()
    const formularioCpo = page.getByRole('form', { name: 'Crear CPO' })
    await formularioCpo.getByLabel('Código').fill(codigo)
    await formularioCpo.getByLabel('Horas', { exact: true }).fill('10')
    await formularioCpo.getByLabel(persona).check()
    await formularioCpo.getByRole('button', { name: 'Crear CPO' }).click()
    const cpos = page.getByRole('list', { name: 'CPOs del servicio' })
    await expect(cpos).toContainText(codigo)
    await expect(cpos).toContainText('Restantes: 10 h')

    // Detalle de la CPO: dos meses de consumo en la matriz que suman 11 horas.
    await cpos.getByRole('link', { name: codigo }).click()
    await expect(page).toHaveURL(/\/cpos\/\d+$/)
    await expect(page.getByRole('heading', { name: `CPO ${codigo}` })).toBeVisible()
    for (const [mes, horas] of [
      ['Enero', '6'],
      ['Febrero', '5'],
    ] as const) {
      const celda = page.getByLabel(`Horas de ${persona} en ${mes} de ${anio}`)
      await celda.fill(horas)
      await celda.press('Enter')
    }
    await expect(page.locator(`tr[data-mes-matriz="${anio}-02"]`)).toContainText('5')
    await expect(page.getByTestId('excedida')).toHaveText('Excedida')
    await expect(page.getByTestId('resumen-consumo')).toContainText('Restantes: -1 h')

    // Un valor no válido no llega a la API: se muestra el error y Escape lo deshace.
    const marzo = page.getByLabel(`Horas de ${persona} en Marzo de ${anio}`)
    await marzo.fill('abc')
    await marzo.press('Enter')
    await expect(page.getByTestId('errores-matriz')).toContainText(
      'Las horas deben ser un número mayor que 0, con 2 decimales como mucho.',
    )
    await marzo.press('Escape')
    await expect(marzo).toHaveValue('')

    // Detalle de la persona.
    await page.goto('/personas')
    await page.getByRole('link', { name: persona }).click()
    await expect(page.getByRole('heading', { name: persona, level: 2 })).toBeVisible()
    const detalle = page.getByTestId('detalle-persona')
    await expect(detalle.locator(`tr[data-mes-persona="${anio}-01"]`)).toContainText(codigo)
    await expect(detalle.locator(`tr[data-mes-persona="${anio}-02"]`)).toContainText(codigo)
    await expect(page.getByTestId('total-anual')).toHaveText('11')

    // Sección «CPOs»: aparece marcada como excedida.
    await page.goto('/cpos')
    const fila = page.locator('tr[data-cpo]', { hasText: codigo })
    await expect(fila).toContainText('Excedida')
    await expect(fila).toContainText('-1')
  } finally {
    await limpiar(request, { codigo, idServicio, persona })
  }
})
