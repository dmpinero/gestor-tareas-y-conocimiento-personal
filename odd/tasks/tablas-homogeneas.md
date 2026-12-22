# Tablas homogéneas

Objetivo: todas las tablas de resultados con el mismo aspecto, orden por cada campo y buscador. Rama `feat/tablas-homogeneas`. Entrega por pantallas (primero el componente + Personas para validar). Tests: Vitest (unitarios) y Playwright (e2e, stack aislado 4960).

## Specs

- S1 «en esta pantalla, y en general en toda la aplicación donde haya tabla de resultados quiero que tengan un aspecto homegeneo».
- S2 «Que permita ordenar por cada uno de los campos».
- S3 «que tenga un filtro para poder buscar».
- S4 «que tengan todas las tablas el mismo aspecto visual. Propón un aspecto atractivo, moderno y coherente con la aplicación». Propuesta aceptada («sí»): componente `TablaDatos` en tarjeta, barra con buscador (sin acentos ni mayúsculas) y contador «X de Y», cabecera gris fija con `CabeceraOrdenable` (↕/↑/↓, `aria-sort`), filas a rayas con resaltado, números a la derecha con cifras tabulares, acciones ✎ 🗑 al final, estado vacío «Ninguna … coincide con “…”» con «Limpiar búsqueda», desplazamiento horizontal dentro de la tarjeta en móvil.
- S5 Las altas en franja (p. ej. «Nombre y apellidos» de Personas) pasan a un botón «+ Nueva …» que abre una modal, como «Crear tarea» (aceptado).
- S6 Pantallas: Personas, Servicios, Códigos de servicio, Subestados (listas → tabla); CPOs, Gantt, Historial de foco, ficha de persona, horas pendientes y visión económica del servicio (añadir buscador y orden). Fuera: Grupos de estados, Workflows, matriz de CPO, calendario, «Mi trabajo» (referencia).
- Supuesto: cada tabla muestra los campos que ya da la API; columnas nuevas que exijan backend (p. ej. servicios/CPOs/horas por persona) se consultan aparte.

## Tasks

- [x] T1 S1-S5 — `TablaDatos` + Personas (inline) — 14a008c (+ a6b17db: ayuda en cabeceras, números sin partir)
- [x] T2 S6 — Servicios, Códigos de servicio, Subestados (delegado: writer en paralelo, superficie disjunta) — c11e5cc
- [x] T3 S6 — CPOs, Gantt, Historial de foco (delegado en paralelo) — 3438c86
- [x] T4 S6 — ficha de persona, horas pendientes, visión económica (delegado en paralelo) — b816241

## Log

- L1 (2026-12-22) «en esta pantalla, y en general en toda la aplicación donde haya tabla de resultados [captura de Personas] quiero que tengan un aspecto homegeneo. Que permita ordenar por cada uno de los campos, que tenga un filtro para poder buscar y que tengan todas las tablas el mismo aspecto visual. Propón un aspecto atractivo, moderno y coherente con la aplicación»
- L2 (2026-12-22) Propuesta presentada (TablaDatos, altas en modal, entregas empezando por Personas). Usuario: «sí».
- L3 Persona en la API solo tiene `id` y `nombre`: T1 muestra la columna Nombre; las columnas extra del boceto quedan para consultar.
- L4 (2026-12-22) T1 hecho: TablaDatos (barra con buscador y contador, cabecera fija ordenable, cebra, vacío con «Limpiar búsqueda») y Personas con alta/renombrado en modal. Auditoría axe nueva de Personas (tabla + modal). Suite 1701 verde, tipos y lint limpios. Se espera el visto bueno del usuario antes de T2.
- L5 (2026-12-22) Usuario: «aplica el mismo patrón». T2–T4 delegados en paralelo (3 writers, superficies disjuntas, TablaDatos y e2e propiedad del padre). Antes se añadió a TablaDatos atributosFila, claseFila y slot pie.
- L6 Integración: e2e servicios y oportunidades-axas-ms3 ajustados a la modal; tooltips de cabecera recuperados con `ayuda`; números sin partir. Suite 1723 verde, vue-tsc limpio, e2e completo verde salvo conocimiento (ambiental) y fallos de arranque en frío que pasan al repetir. Horas pendientes mantiene el formulario de alta sobre la tabla (e2e cpos-excel lo usa sin abrir modal).
