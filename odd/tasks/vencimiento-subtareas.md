# Fecha de vencimiento en subtareas

Objetivo: las subtareas tienen fecha de vencimiento opcional. Rama `feat/vencimiento-subtareas`; entrega `single-pr`.
Tests: backend `uv run pytest tests/unitarios` (integración solo contra MySQL aislado), frontend `pnpm exec vitest run`, e2e Playwright en stack aislado.

## Specs

- S1 — "quiero que las subtareas también puedan tener fecha de vencimiento": campo opcional `fecha_vencimiento` (fecha y hora local, mismo formato `FechaHoraLocal` que la de la tarea) en el alta y la edición de una subtarea. La edición es un reemplazo completo: si falta o es `null`, se vacía. Se devuelve en `SubtareaSalidaEsquema`.
- S2 — Persistencia: la migración nueva (revisa `a3d8f5c2e7b9`) añade a `subtareas` la columna `fecha_vencimiento` DATETIME NULL. Las filas existentes quedan con NULL. El downgrade quita la columna.
- S3 — UI: el alta y la edición de subtareas, en el detalle (fila de alta, formulario de edición, vista de tarjetas y de tabla), permiten fijar, cambiar o vaciar la fecha. La subtarea la muestra como la tarea, con la fecha corta y la cuenta atrás (`VencimientoCorto` y `ContadorVencimiento`), donde ya se ven sus datos: el detalle y las tarjetas de subtarea del tablero.
- S4 — Supuesto (hibernación): mientras la tarea está hibernada, la cuenta atrás de sus subtareas también se detiene. Al reanudar, sus fechas se corren lo mismo que la de la tarea (`vencimiento_al_reanudar`). Si la tarea está en DONE o la subtarea está resuelta, la cuenta atrás se detiene igual que en las tareas.
- S5 — Supuesto (alcance): no se valida contra la fecha de la tarea ni de creación. Las sugerencias y los avisos no cambian. Las subtareas creadas desde un workflow o una oportunidad nacen sin fecha.

## Tasks

- T1 [S1,S2,S4] backend: dominio, casos de uso, repositorio, esquemas, migración y tests. Delegada (escritor en paralelo con T2, superficies disjuntas). Hecha: ae2be91.
- T2 [S1,S3,S4] frontend: tipos, tienda, SubtareasTarea, tablero, tests y e2e. Delegada (escritor en paralelo con T1). Hecha: 5657cab.
- T3 [S1-S5] verificador independiente (riesgo item 1: migración). Hecha: PASS S1-S5, sin bloqueantes.

## Log

- L1 (2026-11-30) Usuario: "quiero que las subtareas también puedan tener fecha de vencimiento"
- L2 Ruta: T1 y T2 en paralelo (dos unidades independientes de varios minutos con superficies disjuntas); T3 lo exige el item 1 (migración).
- L3 Verificación: backend 1926 (BD aislada), vitest 1447, e2e 107/107, verificador PASS S1-S5 (ida y vuelta de la migración conserva filas). Aparte, a pedido del usuario: calendario con foco violeta e iconos del tablero (0e643ed).
