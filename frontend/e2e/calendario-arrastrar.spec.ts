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
