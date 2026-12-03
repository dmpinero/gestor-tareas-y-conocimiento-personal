# CPOs como en la Excel de control

Objetivo: adaptar CPOs y vistas a la Excel de control (`20261123_Knowmadmood_Vida.xlsx`): datos económicos de la CPO, horas «Pdte CPO», vista de persona como su pestaña y vista de CPO como «Internvenciones remotas». Rama `feat/cpos-excel`; entrega `single-pr`. Sigue a `odd/tasks/personas-cpos.md` (v1.76.0).
Tests: backend `uv run pytest tests/unitarios` (integración/bdd/contrato solo contra MySQL aislado con `GESTOR_TESTS_BD_DESECHABLE=1`), frontend `pnpm exec vitest run`, e2e Playwright en stack aislado.

## Specs

- S1 — Datos económicos de la CPO ("sumarle `descripción`, `tarifa €/h`, `facturado €` y `observaciones`. El importe se calcula como horas × tarifa y el pendiente de facturar como importe − facturado."):
  - Alta y edición (`POST /cpos`, `PUT /cpos/{id}`) aceptan además: `descripcion` (opcional, recortada, ≤ 500, vacía → null), `tarifa` (opcional o null; si viene: número > 0, ≤ 2 decimales, ≤ 9999.99), `facturado` (opcional, por defecto 0; número ≥ 0, ≤ 2 decimales, ≤ 99999999.99), `observaciones` (opcional, recortada, ≤ 2000, vacía → null). El PUT es reemplazo completo: lo que falta vuelve a su valor por defecto.
  - Resumen y detalle de CPO devuelven además `descripcion`, `tarifa`, `facturado`, `observaciones`, `importe` (= horas × tarifa redondeado a 2 decimales, null sin tarifa) y `pendiente_facturar` (= importe − facturado, null sin tarifa). Números JSON.
- S2 — Horas «Pdte CPO» ("permitir consumos de una persona sin CPO y asignarlos después a una CPO cuando llegue"):
  - Un consumo pendiente es persona + servicio + mes + horas, sin CPO. Único por (servicio, persona, mes). Mismas reglas de `mes` ("YYYY-MM") y `horas` (> 0, ≤ 2 decimales, ≤ 9999.99) que los consumos de CPO.
  - `GET /servicios/{id}/consumos-pendientes` → `[{id, persona: {id, nombre}, mes, horas}]` por mes descendente y nombre; 404 `"Servicio no encontrado"`.
  - `POST /servicios/{id}/consumos-pendientes` `{persona_id, mes, horas}` → 201 con el consumo pendiente; 422 `"La persona no está asociada al servicio."` (también si la persona no existe); 409 `"Ya hay horas pendientes de CPO de esa persona en ese mes."`.
  - `PUT /servicios/{id}/consumos-pendientes/{id_pendiente}` `{horas}` → 200; `DELETE` → 204. 404 `"Consumo pendiente no encontrado"` (también si es de otro servicio).
  - `POST /servicios/{id}/consumos-pendientes/{id_pendiente}/asignar` `{cpo_id}` → 200 con la CPO detallada: crea el consumo en la CPO (misma persona, mes y horas) y borra el pendiente, en una transacción. 404 `"CPO no encontrada"` si no existe o es de otro servicio; 422 `"La persona no está asociada a la CPO."`; 409 `"Ya hay un consumo de esa persona en ese mes para esta CPO."` (el pendiente se conserva).
  - Quitar una persona del servicio con pendientes en él → 409 `"La persona tiene horas pendientes de CPO en este servicio."`. Borrar un servicio o una persona con pendientes → 409 (los mensajes de «en uso» / «tiene CPOs» existentes; para el servicio: `"El servicio tiene horas pendientes de CPO y no puede eliminarse."`).
- S3 — Vista de persona como su pestaña de la Excel ("Arriba, sus CPO con importe, facturado y pendiente. Debajo, el detalle del año mes a mes: horas del mes, CPO, horas de la CPO y pendientes acumuladas. Selector de año."):
  - `GET /personas/{id}/cpos` → resúmenes de las CPOs donde está la persona (forma de S1) más `horas_persona` (horas consumidas por esa persona en la CPO), ordenadas por servicio y código; 404 `"Persona no encontrada"`.
  - `GET /personas/{id}/consumos` pasa a devolver `[{id, mes, horas, pendiente, servicio: {id, cliente, nombre}, cpo: {id, codigo, horas, tarifa, horas_restantes_fin_mes, servicio: {...}} | null}]`: incluye los consumos pendientes (`pendiente: true`, `cpo: null`). `horas_restantes_fin_mes` = horas de la CPO − todo lo consumido en ella (todas las personas) hasta ese mes inclusive. Orden: mes descendente, después consumos de CPO por código y al final los pendientes.
  - UI `/personas/:id`: selector de año (por defecto el actual; ofrece los años con consumos y el actual). Arriba, tabla de CPOs (código, descripción, servicio, horas, tarifa, importe, facturado, pendiente de facturar, horas de la persona). Debajo, los 12 meses del año en filas: horas del mes (suma de todas sus líneas), y por cada línea código de CPO (o «Pdte CPO»), horas de la CPO, horas incurridas y horas pendientes de la CPO al final del mes; total anual. Los meses sin consumos aparecen vacíos.
  - UI de servicio: sección «Horas pendientes de CPO» con alta (persona del servicio, mes, horas), edición, borrado y «Asignar a CPO» (elige entre las CPOs del servicio que tienen a esa persona).
- S4 — Vista de CPO como «Internvenciones remotas» ("Matriz con los meses en filas y las personas en columnas, editable celda a celda. Columnas de total de horas, € del mes, saldo al inicio y saldo al final del mes, en rojo cuando es negativo."):
  - UI `/cpos/:id`: selector de año (por defecto el actual; años con consumos y el actual). Matriz 12 meses × personas de la CPO; cada celda son las horas de ese consumo y se edita en el sitio: escribir crea o modifica el consumo, vaciarla lo borra (endpoints de consumos existentes), con el error de la API visible si falla. Columnas: total de horas del mes, € del mes (= total × tarifa), saldo al inicio y al final del mes en € (importe − € acumulados de todos los meses anteriores, también de años previos); sin tarifa, los saldos se muestran en horas y no hay columna €. Negativos en rojo. Fila de totales del año.
  - Los datos económicos de S1 se ven en la cabecera de la CPO y se editan en su formulario (también desde la página del servicio); las listas de CPOs muestran importe, facturado y pendiente de facturar.
- S5 — Persistencia: migración nueva (revisa `d1f8b3a7c9e4`): añade a `cpos` `descripcion` VARCHAR(500) NULL, `tarifa` DECIMAL(6,2) NULL, `facturado` DECIMAL(10,2) NOT NULL DEFAULT 0, `observaciones` VARCHAR(2000) NULL; crea `consumos_pendientes` (servicio_id FK RESTRICT, persona_id FK RESTRICT, mes DATE día 1, horas DECIMAL(6,2), único (servicio_id, persona_id, mes)). No cambia datos existentes; el downgrade quita columnas y tabla.

## Tasks

- T1 [S1,S2,S3-API,S5] backend. Delegada: escritor en paralelo con T2 (superficies disjuntas, contrato fijado en S1-S3). Hecha: a21494a.
- T2 [S1-UI,S2-UI,S3-UI,S4] frontend. Delegada: escritor en paralelo con T1. Hecha: 4640e6a (+ 9c31ceb, carrera del e2e).
- T3 [S1-S5] verificador independiente (item 1: migración; item 3: cambia la respuesta de `GET /personas/{id}/consumos`). Hecha: PASS S1-S5, sin bloqueantes.

## Log

- L1 (2026-12-02) Usuario: "Te voy a pasar una excel para que puedas adaptar la interfaz. Lo que quiero es poder controlar por cada persona las CPO que tiene, y para CPO qé consumo ha llevado (pestaña Intervenciones remotas)" + ruta de `20261123_Knowmadmood_Vida.xlsx`.
- L2 (2026-12-02) Propuesta (4 puntos: datos económicos, vista persona, vista CPO matriz, «Pdte CPO») aceptada: "sí". La importación de los datos de la Excel queda para después.
- L3 Supuestos: tarifa opcional (las CPOs existentes no la tienen; sin tarifa no hay columnas €); los pendientes pertenecen a un servicio (la pestaña de persona es por servicio); asignar con conflicto de mes da 409 y no suma.
- L4 Ruta: T1 y T2 en paralelo con superficies disjuntas (backend/ vs frontend/); T3 por items 1 y 3.
- L5 Verificación: backend 2279 (BD aislada), vitest 1600, vue-tsc OK, e2e 112/113 → el fallo era una carrera del propio spec (segundo alta antes de vaciarse el formulario), corregido en 9c31ceb y los specs de CPO pasan. Verificador PASS S1-S5; aviso: el downgrade borra pendientes y datos económicos.
