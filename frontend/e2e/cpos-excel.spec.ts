import { test, expect, type APIRequestContext } from './base'

// CPOs como en la Excel de control: una CPO con tarifa muestra su importe y los
// saldos en € de la matriz (negativos en rojo); las horas «Pdte CPO» se cargan
// en el servicio y se asignan después a la CPO; la página de la persona muestra
// el detalle del año con las líneas de CPO y las «Pdte CPO». Todo se crea con
// nombres únicos y se borra por la API al terminar, aunque el test falle a
// medias (pendientes, CPOs, el servicio y por último la persona).

interface ConIdApi {
  id: number
}

async function limpiar(
  request: APIRequestContext,
  datos: { codigo: string; idServicio: number | null; idPersona: number | null },
): Promise<void> {
  if (datos.idServicio !== null) {
    const pendientes = await request.get(
      `/api/v1/servicios/${datos.idServicio}/consumos-pendientes`,
    )
    if (pendientes.ok()) {
      for (const pendiente of (await pendientes.json()) as ConIdApi[]) {
        await request.delete(
          `/api/v1/servicios/${datos.idServicio}/consumos-pendientes/${pendiente.id}`,
        )
      }
    }
  }
  const cpos = await request.get('/api/v1/cpos')
  if (cpos.ok()) {
    for (const cpo of (await cpos.json()) as (ConIdApi & { codigo: string })[]) {
      if (cpo.codigo === datos.codigo) await request.delete(`/api/v1/cpos/${cpo.id}`)
    }
  }
  if (datos.idServicio !== null) await request.delete(`/api/v1/servicios/${datos.idServicio}`)
  if (datos.idPersona !== null) await request.delete(`/api/v1/personas/${datos.idPersona}`)
}

test('CPO con tarifa: matriz con € y saldos, horas «Pdte CPO» y detalle de la persona', async ({
  page,
  request,
}) => {
  const marca = Date.now()
  const persona = `Persona Excel ${marca}`
  const codigo = `CPO-xl-${marca}`
  const anio = new Date().getFullYear()
  let idServicio: number | null = null
  let idPersona: number | null = null

  try {
    const servicio = await request.post('/api/v1/servicios', {
      data: { cliente: `Cliente xl ${marca}`, nombre: `Servicio xl ${marca}` },
    })
    expect(servicio.status()).toBe(201)
    idServicio = ((await servicio.json()) as ConIdApi).id
    const alta = await request.post('/api/v1/personas', { data: { nombre: persona } })
    expect(alta.status()).toBe(201)
    idPersona = ((await alta.json()) as ConIdApi).id
    const asociar = await request.put(`/api/v1/servicios/${idServicio}/personas`, {
      data: { personas: [idPersona] },
    })
    expect(asociar.ok()).toBe(true)

    // CPO de 10 h a 50 €/h con 100 € facturados: importe 500 €, pendiente 400 €.
    await page.goto(`/servicios/${idServicio}`)
    await page.getByRole('button', { name: 'Nueva CPO' }).click()
    const formulario = page.getByRole('form', { name: 'Crear CPO' })
    await formulario.getByLabel('Código').fill(codigo)
    await formulario.getByLabel('Horas', { exact: true }).fill('10')
    await formulario.getByLabel('Descripción').fill('Intervenciones remotas')
    await formulario.getByLabel('Tarifa (€/h)').fill('50')
    await formulario.getByLabel('Facturado (€)').fill('100')
    await formulario.getByLabel(persona).check()
    await formulario.getByRole('button', { name: 'Crear CPO' }).click()
    const cpo = page.locator('li[data-cpo]', { hasText: codigo })
    await expect(cpo.getByTestId('economico')).toContainText('Importe: 500,00 €')
    await expect(cpo.getByTestId('economico')).toContainText('Pendiente de facturar: 400,00 €')

    // Matriz: enero 4 h (200 €, saldo 300 €) y febrero 7 h (saldo -50 €, en rojo).
    await cpo.getByRole('link', { name: codigo }).click()
    await expect(page.getByRole('heading', { name: `CPO ${codigo}` })).toBeVisible()
    await expect(page.getByTestId('datos-cpo')).toContainText('50,00 €/h')
    const enero = page.getByLabel(`Horas de ${persona} en Enero de ${anio}`)
    await enero.fill('4')
    await enero.press('Enter')
    const filaEnero = page.locator(`tr[data-mes-matriz="${anio}-01"]`)
    await expect(filaEnero).toContainText('200,00 €')
    await expect(filaEnero.locator('td').last()).toHaveText('300,00 €')
    const febrero = page.getByLabel(`Horas de ${persona} en Febrero de ${anio}`)
    await febrero.fill('7')
    await febrero.press('Tab')
    const saldoFebrero = page.locator(`tr[data-mes-matriz="${anio}-02"] td`).last()
    await expect(saldoFebrero).toHaveText('-50,00 €')
    await expect(saldoFebrero).toHaveClass(/text-destructive/)

    // Editar una celda y vaciar otra.
    await enero.fill('3,5')
    await enero.press('Enter')
    await expect(filaEnero).toContainText('175,00 €')
    await febrero.fill('')
    await febrero.press('Enter')
    await expect(page.locator(`tr[data-mes-matriz="${anio}-02"]`)).not.toContainText('350,00 €')
    await expect(page.getByTestId('resumen-consumo')).toContainText('Consumidas: 3,5 h')

    // Horas «Pdte CPO»: marzo se asigna a la CPO y abril queda pendiente.
    await page.goto(`/servicios/${idServicio}`)
    const altaPendiente = page.getByRole('form', { name: 'Añadir horas pendientes' })
    const pendientes = page.getByRole('table', { name: 'Horas pendientes de CPO' })
    const altas = [
      ['03', '2'],
      ['04', '1,5'],
    ] as const
    for (const [indice, [mes, horas]] of altas.entries()) {
      await altaPendiente.getByLabel('Persona').selectOption({ label: persona })
      await altaPendiente.getByLabel('Mes').fill(`${anio}-${mes}`)
      await altaPendiente.getByLabel('Horas').fill(horas)
      await altaPendiente.getByRole('button', { name: 'Añadir horas pendientes' }).click()
      // El formulario se vacía al guardar: esperar al alta antes de la siguiente.
      await expect(pendientes.locator('tr[data-pendiente]')).toHaveCount(indice + 1)
    }
    await pendientes
      .getByRole('button', { name: `Asignar a CPO las horas de ${persona} en Marzo de ${anio}` })
      .click()
    const asignar = page.getByRole('form', {
      name: `Asignar a CPO las horas de ${persona} en Marzo de ${anio}`,
    })
    await asignar.getByRole('combobox').selectOption({ label: codigo })
    await asignar.getByRole('button', { name: 'Asignar' }).click()
    await expect(pendientes.locator('tr[data-pendiente]')).toHaveCount(1)
    await expect(cpo.getByTestId('resumen-consumo')).toContainText('Consumidas: 5,5 h')

    // Página de la persona: su CPO arriba y el detalle del año con «Pdte CPO».
    await page.goto(`/personas/${idPersona}`)
    await expect(page.getByRole('heading', { name: persona, level: 2 })).toBeVisible()
    await expect(page.getByTestId('cpos-persona')).toContainText(codigo)
    const detalle = page.getByTestId('detalle-persona')
    const lineaEnero = detalle.locator(`tr[data-mes-persona="${anio}-01"]`)
    await expect(lineaEnero).toContainText(codigo)
    await expect(lineaEnero).toContainText('3,5')
    await expect(detalle.locator(`tr[data-mes-persona="${anio}-03"]`)).toContainText(codigo)
    await expect(detalle.locator(`tr[data-mes-persona="${anio}-04"]`)).toContainText('Pdte CPO')
    await expect(page.getByTestId('total-anual')).toHaveText('7')
  } finally {
    await limpiar(request, { codigo, idServicio, idPersona })
  }
})
