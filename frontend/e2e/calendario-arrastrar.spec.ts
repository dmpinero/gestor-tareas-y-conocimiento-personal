import { test, expect } from './base'

// Arrastrar una tarea a otro día del calendario cambia el día de su vencimiento y
// conserva la hora.
test('arrastrar una tarea en el calendario cambia su día de vencimiento y conserva la hora', async ({
  page,
  request,
}) => {
  const hoy = new Date()
  const mes = `${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, '0')}`
  const nombre = `Arrastrar e2e ${Date.now()}`
  const creada = await request.post('/api/v1/tareas', {
    data: {
      nombre,
      descripcion: 'Tarea para arrastrar en el calendario',
      fecha_creacion: `${mes}-01T08:00:00`,
      fecha_vencimiento: `${mes}-10T16:45:00`,
    },
  })
  expect(creada.ok()).toBe(true)
  const { id } = (await creada.json()) as { id: number }
  try {
    await page.goto('/tareas')
    await page.getByRole('button', { name: 'Ver como calendario' }).click()
    const tarjeta = page.locator('[data-tarjeta-calendario]', { hasText: nombre })
    await expect(tarjeta).toBeVisible()
    const dia20 = page.getByRole('group', { name: /^\S+, 20 de / }).locator('xpath=..')

    await tarjeta.dragTo(dia20)

    await expect(
      page.getByRole('group', { name: /^\S+, 20 de / }).locator('[data-tarjeta-calendario]', {
        hasText: nombre,
      }),
    ).toBeVisible()
    await expect(page.getByRole('group', { name: /^\S+, 10 de / }).getByText(nombre)).toHaveCount(0)
    const tareas = (await (await request.get('/api/v1/tareas')).json()) as {
      id: number
      fecha_vencimiento: string | null
    }[]
    expect(tareas.find((t) => t.id === id)?.fecha_vencimiento).toBe(`${mes}-20T16:45:00`)
  } finally {
    await request.delete(`/api/v1/tareas/${id}`)
  }
})

// Las subtareas pendientes con vencimiento también aparecen en el calendario y se
// pueden arrastrar: cambia el día de su vencimiento y se conserva la hora.
test('una subtarea con vencimiento aparece en el calendario y se puede arrastrar a otro día', async ({
  page,
  request,
}) => {
  const hoy = new Date()
  const mes = `${hoy.getFullYear()}-${String(hoy.getMonth() + 1).padStart(2, '0')}`
  const nombre = `Padre subtarea e2e ${Date.now()}`
  const creada = await request.post('/api/v1/tareas', {
    data: {
      nombre,
      descripcion: 'Tarea con una subtarea que vence',
      fecha_creacion: `${mes}-01T08:00:00`,
      fecha_vencimiento: `${mes}-25T10:00:00`,
    },
  })
  expect(creada.ok()).toBe(true)
  const { id } = (await creada.json()) as { id: number }
  try {
    const conSubtarea = await request.post(`/api/v1/tareas/${id}/subtareas`, {
      data: { nombre: 'Subtarea que vence', fecha_vencimiento: `${mes}-12T18:30:00` },
    })
    expect(conSubtarea.ok()).toBe(true)

    await page.goto('/tareas')
    await page.getByRole('button', { name: 'Ver como calendario' }).click()
    const dia12 = page.getByRole('group', { name: /^\S+, 12 de / })
    const tarjeta = dia12.locator('[data-subtarea-calendario]', { hasText: nombre })
    await expect(tarjeta).toContainText('Subtarea que vence')
    await expect(tarjeta).toContainText(`Subtarea de: ${nombre}`)

    await tarjeta.dragTo(page.getByRole('group', { name: /^\S+, 18 de / }).locator('xpath=..'))

    await expect(
      page
        .getByRole('group', { name: /^\S+, 18 de / })
        .locator('[data-subtarea-calendario]', { hasText: nombre }),
    ).toBeVisible()
    await expect(dia12.locator('[data-subtarea-calendario]', { hasText: nombre })).toHaveCount(0)
    const tareas = (await (await request.get('/api/v1/tareas')).json()) as {
      id: number
      subtareas: { nombre: string; fecha_vencimiento: string | null }[]
    }[]
    const subtarea = tareas.find((t) => t.id === id)?.subtareas[0]
    expect(subtarea?.fecha_vencimiento).toBe(`${mes}-18T18:30:00`)
  } finally {
    await request.delete(`/api/v1/tareas/${id}`)
  }
})
