import { test, expect, type APIRequestContext } from './base'

// Flujo principal de personas y CPOs: crea una persona, la asocia a un servicio,
// crea una CPO de 10 horas, le carga consumos que la exceden (se marca
// «Excedida») y lo ve en el histórico de la persona y en la sección «CPOs». Los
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

  try {
    const creado = await request.post('/api/v1/servicios', { data: servicio })
    expect(creado.status()).toBe(201)
    idServicio = ((await creado.json()) as ConIdApi).id

    // Alta de la persona en la sección «Personas».
    await page.goto('/personas')
    await expect(page.getByRole('heading', { name: 'Personas', level: 2 })).toBeVisible()
    const alta = page.getByRole('form', { name: 'Crear persona' })
    await alta.getByLabel('Nombre y apellidos').fill(`  ${persona} `)
    await alta.getByRole('button', { name: 'Crear persona' }).click()
    await expect(page.getByRole('list', { name: 'Personas' })).toContainText(persona)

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

    // Detalle de la CPO: dos meses de consumo que suman 11 horas.
    await cpos.getByRole('link', { name: codigo }).click()
    await expect(page).toHaveURL(/\/cpos\/\d+$/)
    await expect(page.getByRole('heading', { name: `CPO ${codigo}` })).toBeVisible()
    const consumo = page.getByRole('form', { name: 'Añadir consumo' })
    for (const [mes, horas] of [
      ['2026-11', '6'],
      ['2026-12', '5'],
    ] as const) {
      await consumo.getByLabel('Persona', { exact: true }).selectOption({ label: persona })
      await consumo.getByLabel('Mes').fill(mes)
      await consumo.getByLabel('Horas').fill(horas)
      await consumo.getByRole('button', { name: 'Añadir consumo' }).click()
      await expect(
        page.getByRole('heading', {
          name: mes === '2026-11' ? 'Noviembre de 2026' : 'Diciembre de 2026',
        }),
      ).toBeVisible()
    }
    await expect(page.getByTestId('excedida')).toHaveText('Excedida')
    await expect(page.getByTestId('resumen-consumo')).toContainText('Restantes: -1 h')

    // El mismo mes otra vez: la API lo rechaza y se muestra su mensaje.
    await consumo.getByLabel('Persona', { exact: true }).selectOption({ label: persona })
    await consumo.getByLabel('Mes').fill('2026-12')
    await consumo.getByLabel('Horas').fill('1')
    await consumo.getByRole('button', { name: 'Añadir consumo' }).click()
    await expect(consumo.getByRole('alert')).toHaveText(
      'Ya hay un consumo de esa persona en ese mes para esta CPO.',
    )

    // Histórico de la persona.
    await page.goto('/personas')
    await page.getByRole('link', { name: persona }).click()
    await expect(page.getByRole('heading', { name: persona, level: 2 })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Diciembre de 2026' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Noviembre de 2026' })).toBeVisible()
    await expect(page.getByTestId('total-general')).toHaveText('Total general: 11 h')

    // Sección «CPOs»: aparece marcada como excedida.
    await page.goto('/cpos')
    const fila = page.locator('tr[data-cpo]', { hasText: codigo })
    await expect(fila).toContainText('Excedida')
    await expect(fila).toContainText('-1')
  } finally {
    await limpiar(request, { codigo, idServicio, persona })
  }
})
