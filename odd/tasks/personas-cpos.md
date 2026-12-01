# Personas, CPOs y consumo de horas

Objetivo: gestionar personas (catálogo existente) asociadas a servicios, CPOs (bolsas de horas) y su consumo mensual, con históricos. Rama `feat/personas-cpos`; entrega `single-pr`.
Tests: backend `uv run pytest tests/unitarios` (integración/bdd/contrato solo contra MySQL aislado con `GESTOR_TESTS_BD_DESECHABLE=1`), frontend `pnpm exec vitest run`, e2e Playwright en stack aislado.

## Specs

- S1 — "Quiero poder gestionar personas y asociarlas a los servicios que creo. De cada persona se guardará nombre y 2 apellidos (en un solo campo)." Se reutiliza el catálogo `personas` existente (L3): campo único `nombre` (1-100 caracteres, recortado, único sin distinguir mayúsculas). API nueva, además del `GET /api/v1/personas` actual (sin cambios en su respuesta `{id, nombre}`):
  - `POST /personas` `{nombre}` → 201 `{id, nombre}`; 409 `"Ya existe una persona con ese nombre."`; 422 si vacío o > 100.
  - `PUT /personas/{id}` `{nombre}` → 200; 404 `"Persona no encontrada"`; 409 duplicado.
  - `DELETE /personas/{id}` → 204; 404; 409 `"La persona está en uso y no puede eliminarse."` si tiene tareas, servicios, CPOs o consumos.
  - `GET /servicios/{id}/personas` → personas del servicio ordenadas por nombre (sin mayúsculas ni acentos). `PUT /servicios/{id}/personas` `{personas: [id, ...]}` reemplaza el conjunto (ids repetidos se ignoran) → 200 con la lista; 404 servicio o `"Persona no encontrada"` si un id no existe; 409 `"La persona tiene CPOs de este servicio."` si se quita una persona que está en alguna CPO del servicio.
  - Borrar un servicio con CPOs → 409 `"El servicio tiene CPOs y no puede eliminarse."`; sin CPOs, se borra con sus asociaciones.
- S2 — "También quiero gestionar CPOs, una CPO es una bolsa de horas asociada a un servicio y a una o más personas. De cada CPO quiero almacenar el código, las horas, el servicio al que está asociado y las personas que tiene asociadas."
  - Campos: `codigo` (1-50, recortado, único global sin distinguir mayúsculas), `horas` (número > 0, como mucho 2 decimales, ≤ 99999.99), `servicio_id` (no cambia tras el alta), `personas` (≥ 1 id, todas asociadas al servicio).
  - `GET /cpos` → todas las CPOs (resumen), ordenadas por servicio (cliente, nombre) y código. `GET /servicios/{id}/cpos` → las del servicio, por código; 404 si el servicio no existe.
  - `POST /cpos` `{codigo, horas, servicio_id, personas}` → 201 CPO detallada. `GET /cpos/{id}` → detallada. `PUT /cpos/{id}` `{codigo, horas, personas}` → 200. `DELETE /cpos/{id}` → 204, borra sus consumos.
  - Errores: 404 `"CPO no encontrada"`, `"Servicio no encontrado"`, `"Persona no encontrada"`; 409 `"Ya existe una CPO con ese código."`; 422 `"Las personas de la CPO deben estar asociadas a su servicio."`; 422 si `personas` vacía; 409 `"La persona tiene consumos en esta CPO."` si el PUT quita una persona con consumos.
  - Resumen: `{id, codigo, horas, servicio: {id, cliente, nombre}, personas: [{id, nombre}], horas_consumidas, horas_restantes, excedida}`. `horas_restantes = horas - horas_consumidas` (puede ser negativa); `excedida = horas_consumidas > horas`. Horas como número JSON.
  - Detallada: resumen + `consumos: [{id, persona: {id, nombre}, mes: "YYYY-MM", horas}]`, por mes descendente y después por nombre de persona.
- S3 — "Cada persona irá descontando horas de la CPO cada mes." Carga manual (L2): un consumo por persona + CPO + mes.
  - `POST /cpos/{id}/consumos` `{persona_id, mes: "YYYY-MM", horas}` → 201 CPO detallada. `PUT /cpos/{id}/consumos/{id_consumo}` `{horas}` → 200 CPO detallada. `DELETE /cpos/{id}/consumos/{id_consumo}` → 200 CPO detallada.
  - `horas` > 0, ≤ 2 decimales, ≤ 9999.99. `mes` con formato `YYYY-MM` válido (422 si no).
  - Errores: 404 `"CPO no encontrada"`, `"Consumo no encontrado"` (también si es de otra CPO); 422 `"La persona no está asociada a la CPO."`; 409 `"Ya hay un consumo de esa persona en ese mes para esta CPO."`.
  - El exceso se permite y se marca: "si un consumo supera las horas que le quedan a la CPO, se permite pero se marca como **excedida**" (L2).
- S4 — "Quiero poder visualizar el histórico de CPOS, con su consumo y el histórico de consumo de cada persona"
  - `GET /personas/{id}/consumos` → `[{id, mes, horas, cpo: {id, codigo, servicio: {id, cliente, nombre}}}]` por mes descendente y código; 404 si la persona no existe.
  - UI (textos en español, convención del proyecto):
    - Vista «Personas» (`/personas`, entrada en la barra lateral): listado, alta, renombrar, borrar (con el 409 visible). Cada persona enlaza a su histórico.
    - Vista «Persona» (`/personas/:id`): histórico de consumo mes a mes (mes, CPO, servicio, horas) con total por mes y total general.
    - Página del servicio (`VistaServicio`): sección «Personas» (asociar/desasociar del catálogo) y sección «CPOs» (listado con barra consumido/restante, marca «Excedida», alta y edición de CPO). Cada CPO enlaza a su detalle.
    - Vista «CPO» (`/cpos/:id`): datos, barra de consumo, histórico mes a mes desglosado por persona, alta/edición/borrado de consumos.
    - Vista «CPOs» (`/cpos`, entrada en la barra lateral): histórico de todas las CPOs con servicio, horas, consumidas, restantes y marca de excedida.
- S5 — Persistencia: migración nueva (revisa `c4e7a1f9d2b6`) crea `servicio_personas` (PK servicio_id+persona_id; FK servicio CASCADE, persona RESTRICT), `cpos` (codigo único, horas DECIMAL(7,2), servicio_id FK RESTRICT), `cpo_personas` (PK; FK cpo CASCADE, persona RESTRICT) y `consumos_cpo` (cpo_id FK CASCADE, persona_id FK RESTRICT, mes DATE día 1, horas DECIMAL(6,2), único (cpo_id, persona_id, mes)). No cambia datos existentes; el downgrade borra las tablas.

## Tasks

- T1 [S1,S2,S3,S4-API,S5] backend: dominio, casos de uso, repositorios, esquemas, enrutadores, migración y tests (unitarios + integración contra BD aislada + contrato OpenAPI). Delegada: escritor en paralelo con T2 (unidades independientes de varios minutos, superficies disjuntas, contrato fijado en S1-S4). Hecha: f8d4781.
- T2 [S1,S2,S3,S4-UI] frontend: tipos, api, stores, vistas, barra lateral, router, tests vitest y e2e. Delegada: escritor en paralelo con T1. Hecha: 297bdde.
- T3 [S1-S5] verificador independiente (riesgo item 1: migración y borrado de personas/servicios). Hecha: PASS S1-S5, sin bloqueantes.

## Log

- L1 (2026-12-01) Usuario: "Quiero poder gestionar personas y asociarlas a los servicios que creo. De cada persona se guardará nombre y 2 apellidos (en un solo campo). También quiero gestionar CPOs, una CPO es una bolsa de horas asociada a un servicio y a una o más personas. De cada CPO quiero almacenar el código, las horas, el servicio al que está asociado y las personas que tiene asociadas. Cada persona irá descontando horas de la CPO cada mes. Quiero poder visualizar el histórico de CPOS, con su consumo y el histórico de consumo de cada persona"
- L2 (2026-12-01) Propuesta aceptada ("ok"): consumo manual por persona+CPO+mes, único; exceso permitido y marcado como excedida; personas de la CPO solo entre las del servicio.
- L3 (2026-12-01) Usuario: "sí, reutiliza el catálogo existente" (catálogo `personas` de las tareas, 18 filas en prod, incluye equipos).
- L4 Ruta: T1 y T2 en paralelo con superficies disjuntas (backend/ vs frontend/); T3 por item 1 (migración, reglas de borrado).
- L5 Verificación: backend 2172 (BD aislada, ruff/lint-imports/bandit limpios), vitest 1572, vue-tsc OK, verificador PASS S1-S5 (ida y vuelta de la migración conserva filas). Avisos no bloqueantes: consumo con persona inexistente da 422 (no 404); `servicio_id` extra en PUT /cpos se ignora; unicidad sensible a acentos (igual que el catálogo). e2e: 112/112 en la segunda pasada (la primera, 111/112 con un cuelgue en tareas.spec:929 bajo carga (verificador en paralelo); tareas.spec aislado 50/50).
