import { test, expect, type APIRequestContext, type Page } from './base'

// Ancho del tablero: las columnas se reparten el ancho disponible sin
// desplazamiento horizontal, y «2 tarjetas por fila» es un máximo: cada columna
// muestra 2 solo si tiene sitio. Cada test crea su grupo y sus tareas con una
// marca única y filtra por ella.

async function crearGrupo(
  request: APIRequestContext,
  nombre: string,
  estados: string[],
): Promise<number> {
  const creado = await request.post('/api/v1/grupos-estados', { data: { nombre } })
  expect(creado.status()).toBe(201)
  const { id } = (await creado.json()) as { id: number }
  for (const estado of estados) {
    const respuesta = await request.post(`/api/v1/grupos-estados/${id}/estados`, {
      data: { nombre: estado },
    })
    expect(respuesta.status()).toBe(201)
  }
  return id
}

async function crearTareas(
  request: APIRequestContext,
  marca: string,
  idGrupo: number,
  cantidad: number,
): Promise<void> {
  for (let i = 1; i <= cantidad; i++) {
    const respuesta = await request.post('/api/v1/tareas', {
      data: {
        nombre: `${marca} tarea ${i}`,
        descripcion: 'Ancho del tablero',
        fecha_creacion: '2026-01-01T09:00:00',
        grupo_estados_id: idGrupo,
      },
    })
    expect(respuesta.status()).toBe(201)
  }
}

async function abrirTablero(page: Page, grupo: string, marca: string): Promise<void> {
  await page.goto('/tareas')
  await page.getByRole('button', { name: 'Ver como tablero' }).click()
  await page.getByRole('combobox', { name: 'Grupo del tablero' }).selectOption({ label: grupo })
  await page.getByLabel('Buscar').fill(marca)
  await page.getByRole('radio', { name: '2' }).check()
}

// Ninguna fila de columnas del tablero ni la página desplazan en horizontal.
async function sinDesplazamientoHorizontal(page: Page): Promise<void> {
  const desbordes = await page.evaluate(() => {
    const filas = [...document.querySelectorAll('[data-columnas-tablero]')]
    return [
      document.documentElement.scrollWidth > document.documentElement.clientWidth,
      ...filas.map((fila) => fila.scrollWidth > fila.clientWidth),
    ]
  })
  expect(desbordes.length).toBeGreaterThan(1)
  expect(desbordes.every((desborda) => !desborda)).toBe(true)
}

// Posición vertical de las tarjetas de una columna: dos en la misma fila
// comparten la coordenada.
async function filasDeTarjetas(page: Page, estado: string): Promise<number> {
  const tops = await page
    .getByRole('region', { name: `Estado ${estado}` })
    .locator('[data-tarjeta]')
    .evaluateAll((tarjetas) => tarjetas.map((t) => Math.round(t.getBoundingClientRect().top)))
  return new Set(tops).size
}

test.describe('con una pantalla de portátil', () => {
  test.use({ viewport: { width: 1366, height: 800 } })

  test('5 estados con 2 tarjetas por fila caben sin desplazamiento horizontal', async ({
    page,
    request,
  }) => {
    const marca = `Ancho${Date.now()}`
    const grupo = `Grupo ${marca}`
    const estados = ['PENDIENTE', 'EN CURSO', 'EN ESPERA', 'HIBERNADA', 'REALIZADA']
    const id = await crearGrupo(request, grupo, estados)
    await crearTareas(request, marca, id, 4)

    await abrirTablero(page, grupo, marca)
    await expect(
      page.getByRole('region', { name: 'Estado PENDIENTE' }).locator('[data-tarjeta]'),
    ).toHaveCount(4)
    for (const estado of estados) {
      await expect(page.getByRole('region', { name: `Estado ${estado}` })).toBeInViewport()
    }
    await sinDesplazamientoHorizontal(page)
    await page.screenshot({ path: 'e2e/capturas/tablero-ancho-5-estados.png' })
  })

  test('una subtarea vencida y asignada en una columna estrecha no pone su nombre en vertical', async ({
    page,
    request,
  }) => {
    const marca = `AnchoSub${Date.now()}`
    const grupo = `Grupo ${marca}`
    const estados = ['PENDIENTE', 'EN CURSO', 'EN ESPERA', 'HIBERNADA', 'REALIZADA']
    const id = await crearGrupo(request, grupo, estados)
    const creada = await request.post('/api/v1/tareas', {
      data: {
        nombre: `${marca} tarea`,
        descripcion: 'Subtareas en columnas estrechas',
        fecha_creacion: '2026-01-01T09:00:00',
        grupo_estados_id: id,
      },
    })
    expect(creada.status()).toBe(201)
    const { id: idTarea } = (await creada.json()) as { id: number }
    // Solo la subtarea contiene el término buscado: así la tarjeta la despliega.
    const termino = `Busca${marca}`
    const conSubtarea = await request.post(`/api/v1/tareas/${idTarea}/subtareas`, {
      data: {
        nombre: `Modificar oferta CEITA ${termino}`,
        fecha_vencimiento: '2026-01-10T10:00:00',
        asignado: 'Juan Bravo',
      },
    })
    expect(conSubtarea.ok()).toBe(true)

    await page.goto('/tareas')
    await page.getByRole('button', { name: 'Ver como tablero' }).click()
    await page.getByRole('combobox', { name: 'Grupo del tablero' }).selectOption({ label: grupo })
    await page.getByLabel('Buscar').fill(termino)
    await page.getByRole('radio', { name: '1' }).check()

    const nombre = page.locator('[data-subtarea] [data-nombre-subtarea]', { hasText: termino })
    // Sin `toBeVisible`: con el fallo, el nombre tenía casi 0 px de ancho.
    await expect(nombre).toHaveCount(1)
    const caja = await nombre.boundingBox()
    // En vertical, el nombre medía unos pocos píxeles de ancho y cientos de alto.
    expect(caja!.width).toBeGreaterThan(120)
    expect(caja!.height).toBeLessThan(80)
    await sinDesplazamientoHorizontal(page)
  })
})

test.describe('con una pantalla ancha', () => {
  test.use({ viewport: { width: 1600, height: 900 } })

  test('con sitio, una columna muestra 2 tarjetas por fila', async ({ page, request }) => {
    const marca = `AnchoDos${Date.now()}`
    const grupo = `Grupo ${marca}`
    const id = await crearGrupo(request, grupo, ['Pendiente', 'Hecho'])
    await crearTareas(request, marca, id, 4)

    await abrirTablero(page, grupo, marca)
    await expect(
      page.getByRole('region', { name: 'Estado Pendiente' }).locator('[data-tarjeta]'),
    ).toHaveCount(4)
    expect(await filasDeTarjetas(page, 'Pendiente')).toBe(2)
    await sinDesplazamientoHorizontal(page)

    await page.getByRole('radio', { name: '1' }).check()
    expect(await filasDeTarjetas(page, 'Pendiente')).toBe(4)
  })
})
