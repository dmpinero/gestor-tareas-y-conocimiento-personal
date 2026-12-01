# Servicios

Objetivo: nueva sección «Servicios» con servicios creados por el usuario; cada uno es una página propia. Rama `feat/servicios`; entrega `single-pr`.
Tests: backend `uv run pytest tests/unitarios` (integración solo contra MySQL aislado), frontend `pnpm exec vitest run` + `pnpm run type-check`, e2e Playwright en stack aislado.

## Specs

- S1 — "quiero crear una nueva opción denominada servicios": nueva sección «Servicios» en la barra lateral (grupo General, tras Oportunidades), con su propio icono y color, y ruta `/servicios`.
- S2 — "dentro quiero poder crear distintos servicios ... Cada servicio a crear llevará los campos Cliente y nombre del servicio": la página `/servicios` lista los servicios y tiene un formulario para crear uno con «Cliente» y «Nombre del servicio», ambos obligatorios (hasta 200 caracteres, sin espacios sobrantes).
- S3 — "cada vez que cree uno se visualizará como una página dentro, como se ve actualmente con Oportunidades y Oportunidades ANES": cada servicio aparece como subapartado de «Servicios» en la barra lateral, igual que los de Oportunidades, con la etiqueta «Cliente – Nombre», y abre su página `/servicios/<id>`. Al crear uno, aparece en la barra sin recargar.
- S4 — Respuesta del usuario: «Solo sus datos». La página de un servicio muestra Cliente y Nombre del servicio, y permite editarlos y borrar el servicio, con confirmación. Al borrarlo desaparece de la barra y se vuelve a `/servicios`. Un id inexistente muestra «Servicio no encontrado».
- S5 — Supuestos:
  - No puede haber dos servicios con el mismo cliente y nombre (409, mensaje «Ya existe un servicio con ese cliente y nombre.»).
  - Orden por cliente y después por nombre, sin distinguir mayúsculas.

Contrato API:
- `GET /api/v1/servicios` → `[{id, cliente, nombre}]`, ordenado.
- `POST /api/v1/servicios` `{cliente, nombre}` → 201, o 409 si está duplicado, o 422 si no es válido.
- `GET /api/v1/servicios/{id}` → 200 o 404.
- `PUT /api/v1/servicios/{id}` `{cliente, nombre}` → 200, 404, 409 o 422.
- `DELETE /api/v1/servicios/{id}` → 204 o 404.

Migración nueva (revisa `b7e2c9d4f1a6`): tabla `servicios` con `id` PK, `cliente` VARCHAR(200) NOT NULL, `nombre` VARCHAR(200) NOT NULL y UNIQUE(`cliente`, `nombre`). El downgrade la borra.

## Tasks

- T1 [S2,S4,S5] backend: dominio, casos de uso, repositorio, router, migración y tests. Delegada, en paralelo con T2. Hecha: 4474150; arreglo de orden con acentos 4788f19.
- T2 [S1-S5] frontend: api, tienda, barra lateral, vistas, rutas, tests, e2e y README. Delegada, en paralelo con T1. Hecha: a0dceeb y el e2e 1cefbf9.
- T3 [S1-S5] verificador independiente (item 1: migración). Hecha: PASS S1-S5, sin bloqueantes.

## Log

- L1 (2026-12-01) Usuario: "quiero crear una nueva opción denominada servicios, dentro quiero poder crear distintos servicios, cada vez que cree uno se visualizará como una página dentro, como se ve actualmente con Oportunidades y Oportunidades ANES. Cada servicio a crear llevará los campos Cliente y nombre del servicio"
- L2 Pregunta: qué muestra la página de cada servicio. Respuesta: "Solo sus datos (Recomendado)".
- L3 Ruta: T1 y T2 en paralelo, con superficies disjuntas. T3 por el item 1.
- L4 Verificación: backend 1972 (BD aislada), vitest 1495, e2e 105/109 en la pasada completa. Los 3 fallos ajenos eran por tiempo y pasan al repetirlos; el e2e de servicios se corrigió (locator) y pasa 2/2. Verificador: PASS S1-S5. De su aviso 1, el orden con acentos ahora coincide entre backend y frontend (4788f19).
