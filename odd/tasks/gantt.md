# Diagramas de Gantt propios

Objetivo: crear y editar diagramas de Gantt propios (independientes de las tareas) con `@svar-ui/vue-gantt` (MIT, v2.8.4, ya añadida en 89f8f8a), en un apartado «Gantt» dentro de «Configuración». Rama `feat/gantt`; entrega `single-pr`.
Tests: backend `uv run pytest tests/unitarios` (integración/bdd/contrato solo contra MySQL aislado con `GESTOR_TESTS_BD_DESECHABLE=1`), frontend `pnpm exec vitest run`, e2e Playwright en stack aislado.

## Specs

- S1 — "Me gustaría poder crear Diagramas de Gantt visualmente atractivos. Esta opción iría dentro de Configuración. en un nuevo apartado denominado Gantt." + "Gann propio" (L2): diagramas propios con sus tareas, fechas y dependencias, guardados aparte de las tareas de la app.
- S2 — Diagramas (API):
  - Campos: `nombre` (1-200, recortado, único sin distinguir mayúsculas), `descripcion` (opcional, recortada, ≤ 1000, vacía → null).
  - `GET /gantt` → `[{id, nombre, descripcion, num_tareas, inicio, fin, actualizado}]` por nombre (sin mayúsculas ni acentos). `inicio`/`fin`: fecha mínima de inicio y máxima de fin de sus tareas ("YYYY-MM-DD") o null si no tiene. `actualizado`: fecha y hora local de la última modificación (formato `FechaHoraLocal` del proyecto).
  - `POST /gantt` `{nombre, descripcion}` → 201 diagrama detallado (sin tareas). `GET /gantt/{id}` → detallado. `PUT /gantt/{id}` `{nombre, descripcion}` → 200 detallado. `DELETE /gantt/{id}` → 204 (borra tareas y enlaces).
  - Errores: 404 `"Diagrama no encontrado"`; 409 `"Ya existe un diagrama con ese nombre."`; 422 por validación.
  - Detallado: `{id, nombre, descripcion, actualizado, tareas: [{id, texto, inicio, fin, progreso, tipo, padre}], enlaces: [{id, origen, destino, tipo}]}`. Tareas en su orden guardado; `padre` es el id de otra tarea del diagrama o null.
- S3 — Contenido del diagrama (API): `PUT /gantt/{id}/contenido` `{tareas: [{clave, texto, inicio, fin, progreso, tipo, padre}], enlaces: [{origen, destino, tipo}]}` reemplaza todas las tareas y enlaces en una transacción y devuelve el detallado con los ids nuevos (el orden del array es el orden guardado; actualiza `actualizado`).
  - `clave`: texto 1-64, única en la petición; `padre`, `origen` y `destino` son claves de esa misma petición (o null en `padre`).
  - `texto` 1-200 recortado; `inicio`/`fin` "YYYY-MM-DD" con `inicio ≤ fin`; `progreso` entero 0-100; `tipo` ∈ `tarea`, `resumen`, `hito` (un hito tiene `inicio == fin`); enlaces `tipo` ∈ `fin_inicio`, `inicio_inicio`, `fin_fin`, `inicio_fin`. Máximo 500 tareas y 1000 enlaces.
  - Errores 422 (ningún cambio guardado): `"Las claves de las tareas deben ser únicas."`, `"La tarea «{texto}» termina antes de empezar."`, `"El hito «{texto}» debe empezar y terminar el mismo día."`, `"La tarea «{texto}» tiene un padre que no existe."`, `"Las tareas no pueden ser padres de sí mismas ni formar ciclos."`, `"Un enlace apunta a una tarea que no existe."`, `"Un enlace no puede unir una tarea consigo misma."`, `"Hay enlaces repetidos."`; 404 `"Diagrama no encontrado"`.
- S4 — UI (textos en español; mismo estilo visual que «Mi trabajo», ver memoria/convención: cabecera, tarjetas, tabla, botones success/destructive, formularios, estados vacío/carga/error):
  - Barra lateral: entrada «Gantt» dentro de la sección «Configuración», debajo de «Ajustes». Rutas `/gantt` (listado) y `/gantt/:id` (editor).
  - `/gantt`: tabla de diagramas (nombre, descripción, nº de tareas, inicio, fin, actualizado) con alta (nombre y descripción), renombrar/editar descripción y borrar con confirmación; pulsar un diagrama abre el editor.
  - `/gantt/:id`: cabecera con nombre y descripción, y el componente `Gantt` de SVAR dentro de su tema `Willow`/`WillowDark` según el modo claro/oscuro de la app, con barra de herramientas, menú contextual, editor de tareas, dependencias arrastrando, mover/redimensionar barras, progreso, tareas resumen e hitos, zoom y fines de semana resaltados. Textos en español (locale `es` de `@svar-ui/gantt-locales`; lo que falte de `core-locales`, traducido por nosotros).
  - Guardado explícito: botón «Guardar» (envía `PUT /gantt/{id}/contenido`), indicador de cambios sin guardar, y confirmación de descarte al salir con cambios (patrón `useConfirmarDescarte` existente). Errores de la API visibles.
  - Diagrama vacío: mensaje y botón para añadir la primera tarea.
- S6 — "puedes hacer que sea configurable el color de las tareas, subtareas e hitos?" + alcance elegido: "Por diagrama" (L7):
  - Cada diagrama guarda 4 colores hexadecimales `#rrggbb`: `tarea` (tarea sin padre), `subtarea` (tarea con padre), `resumen` (tarea resumen) e `hito`. Por defecto: `#3b82f6`, `#0ea5e9`, `#059669`, `#9333ea`.
  - API: el detallado incluye `colores: {tarea, subtarea, resumen, hito}`; `PUT /gantt/{id}/contenido` acepta `colores` opcional (si falta, se conservan); un color que no sea `#rrggbb` → 422. Se guardan en minúsculas.
  - UI: botón «Colores» en la cabecera del editor que despliega un selector por tipo y «Restablecer colores»; el diagrama se repinta al momento, cuenta como cambio sin guardar y se guarda con «Guardar».
  - Persistencia: 4 columnas en `gantt_diagramas` dentro de la migración `f5d1b8e3a7c2` (aún no publicada).
- S5 — Persistencia: migración nueva (revisa `b6e4a2d8f1c3`) crea `gantt_diagramas` (nombre único con la intercalación de catálogo, descripcion, actualizado DATETIME), `gantt_tareas` (diagrama_id FK CASCADE, padre_id FK a gantt_tareas CASCADE NULL, orden, texto, inicio DATE, fin DATE, progreso SMALLINT, tipo con CHECK) y `gantt_enlaces` (diagrama_id FK CASCADE, origen_id y destino_id FK a gantt_tareas CASCADE, tipo con CHECK, único (origen_id, destino_id, tipo)). No cambia datos existentes; el downgrade borra las tablas.

## Tasks

- T1 [S2,S3,S5] backend. Delegada: escritor en paralelo con T2 (superficies disjuntas, contrato fijado en S2-S3). Hecha: 36723a3.
- T2 [S1,S4] frontend. Delegada: escritor en paralelo con T1. Hecha: ae79814 (+ iconos de SVAR servidos desde la app, `:fonts="false"`).
- T3 [S1-S5] verificador independiente (item 1: migración; item 5: dependencia nueva). Hecha: PASS S1-S5, sin bloqueantes.
- T4 [S6] colores por diagrama, backend + frontend. Inline (unidad única, dependiente entre capas). Hecha: 3b669c0, fae16d8; verificador PASS S6 (item 1).

## Log

- L1 (2026-12-04) Usuario: "Me gustaría poder crear Diagramas de Gantt visualmente atractivos. Esta opción iría dentro de Configuración. en un nuevo apartado denominado Gantt. ¿Puedes mirar si se puede hacer con la librería de https://svar.dev/vue/?"
- L2 (2026-12-04) Investigado SVAR (MIT, Vue 3, PRO de pago para exportar PDF/PNG, camino crítico, auto-planificación, baselines, undo). Usuario: "Gann propio".
- L3 Supuestos: varios diagramas con nombre; granularidad de días; guardado explícito con botón (contenido completo, reemplazo); sin exportación (es PRO).
- L4 Ruta: T1 y T2 en paralelo; T3 por items 1 y 5. Dependencia añadida en 89f8f8a.
- L5 Verificación: backend 2365 (BD aislada), vitest 1652, vue-tsc y build OK, e2e 114/114. Verificador PASS S1-S5 (migración ida y vuelta idéntica, ninguna petición a cdn.svar.dev, lockfile congelado OK, paquetes @svar-ui MIT). Avisos: unicidad sensible a acentos; errores de validación de FastAPI en inglés para nombre/descripción (el frontend valida antes); el botón «Nueva tarea» de SVAR no usa el verde de la app.
- L6 Preview levantado en 4960 para que el usuario pruebe.
- L7 (2026-12-04) Usuario: "puedes hacer que sea configurable el color de las tareas, subtareas e hitos?" → alcance: "Por diagrama". Supuesto: subtarea = tarea con padre; también se configura la tarea resumen. Las columnas van en la migración f5d1b8e3a7c2 porque no está publicada.
- L8 T4: backend + migración (columnas de color en f5d1b8e3a7c2) y frontend (botón «Colores», variables CSS y reglas por barra para las subtareas vía `data-task-id`). Verificación: backend 2377/2378 en BD aislada (el que falla es intermitente y ajeno: contrato `PATCH /tareas/{id}/vencimiento`, 1 de 5 al repetirlo, no toca Gantt), vitest 1660, vue-tsc OK, e2e gantt 2/2 (colores computados en Chromium real).
- L9 Verificador T4: PASS (migración ida y vuelta idéntica fuera de gantt_*, probes de API, vitest/vue-tsc). Avisos: `colores: null` explícito conserva los colores; `color-mix` requiere navegador moderno. Preview regenerado en 4960.
