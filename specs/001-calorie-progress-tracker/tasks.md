---
description: "Lista de tareas de implementación de RetoFit PE"
---

# Tasks: RetoFit PE

**Input**: [Design documents](./)

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Incluidos en la fase final porque el usuario solicitó explícitamente implementar primero backend/seed, luego frontend y finalmente pruebas y validación.

**Organization**: Las fases de historias siguen sus prioridades y cada tarea da rutas y
dependencias concretas. Dentro de cada historia se implementa backend antes de su UI;
todas las pruebas automatizadas se agrupan después de las historias.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Puede ejecutarse en paralelo con tareas de archivos distintos, sin dependencias pendientes.
- **[Story]**: Historia correspondiente (`US1` a `US5`).
- Cada tarea incluye las rutas concretas que crea o modifica.
- Las restricciones de campos se citan desde [data-model.md](./data-model.md) usando
  `Entidad.campo`; ese documento es la fuente canónica.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Inicializar los proyectos y dependencias del monorepo.

- [X] T001 Crear el proyecto Django y sus dependencias en `backend/manage.py`, `backend/config/settings.py`, `backend/config/urls.py` y `backend/requirements.txt`.
- [X] T002 Crear `.gitignore` y `backend/.env.example` para excluir secretos y documentar `DATABASE_URL`, `SECRET_KEY` y `GEMINI_API_KEY` sin valores reales.
- [X] T003 [P] Inicializar React/Vite y scripts de desarrollo/build en `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.js` y `frontend/src/main.jsx`.
- [X] T004 Configurar Tailwind, Vitest/React Testing Library con jsdom, el script `npm run test` y estilos mobile-first en `frontend/package.json`, `frontend/vite.config.js`, `frontend/src/index.css` y `frontend/.env.example`, con `VITE_API_BASE_URL` como única configuración pública.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Completar configuración y contratos compartidos antes de las historias.

- [X] T005 Configurar PostgreSQL exclusivo desde `DATABASE_URL`, cargar `.env` local y fijar `America/Lima` en `backend/config/settings.py` y `backend/.env.example`; analizar y validar la URL sin fallback a SQLite.
- [X] T006 Registrar Django Ninja y montar el router raíz bajo `/api/v1/` en `backend/config/api.py` y `backend/config/urls.py`.
- [X] T007 Configurar `django-ninja-jwt`, rotación/revocación de refresh, CORS por origen permitido y autorización compartida en `backend/config/settings.py` y `backend/core/auth.py`.
- [X] T008 Definir el formato común de errores, códigos HTTP y mensajes en español en `backend/core/errors.py` y `backend/config/api.py`.
- [X] T009 Crear el cliente Axios de `frontend/src/api/client.js` con `VITE_API_BASE_URL`, interceptor Bearer desde memoria y renovación controlada con refresh cookie/CSRF.
- [X] T010 Crear el shell responsive, navegación y rutas públicas/protegidas en `frontend/src/app/App.jsx`, `frontend/src/app/routes.jsx` y `frontend/src/app/ProtectedRoute.jsx`.

**Checkpoint**: Base PostgreSQL, rutas versionadas, configuración JWT/CORS y cliente web disponibles.

---

## Phase 3: User Story 1 - Crear cuenta y configurar perfil (Priority: P1) 🎯 MVP

**Goal**: Registrar/iniciar sesión con datos aislados y completar un perfil con metas calculadas.

**Independent Test**: Crear dos cuentas, completar el perfil de una, comprobar TMB/GET/metas y confirmar que la segunda cuenta no puede leer ni modificar esos datos.

### Implementation for User Story 1

- [X] T011 [US1] Crear modelos y migraciones de Cuenta y Perfil en `backend/accounts/models.py` y `backend/accounts/migrations/`; aplicar las definiciones canónicas de [data-model.md](./data-model.md): `Cuenta.id`, `Cuenta.email`, `Cuenta.password_hash`, `Cuenta.is_active`, `Cuenta.created_at`, `Cuenta.updated_at`; `Perfil.user`, `Perfil.full_name`, `Perfil.sex`, `Perfil.age`, `Perfil.height_cm`, `Perfil.current_weight_kg`, `Perfil.goal_weight_kg`, `Perfil.profession`, `Perfil.work_activity_level`, `Perfil.gym_days_per_week`, `Perfil.allergies_restrictions`, `Perfil.routine_notes`, `Perfil.bmr_kcal`, `Perfil.base_tdee_kcal`, `Perfil.daily_calorie_goal_kcal`, `Perfil.protein_goal_g`, `Perfil.carbohydrate_goal_g`, `Perfil.fat_goal_g`, `Perfil.is_complete`.
- [X] T012 [US1] Implementar en `backend/accounts/services.py` el cálculo Mifflin-St Jeor, GET, déficit con piso y macros, recalculando metas en la misma transacción al completar/editar Perfil según [spec.md](./spec.md) FR-004–FR-005 y [data-model.md](./data-model.md) `Perfil.bmr_kcal`, `Perfil.base_tdee_kcal`, `Perfil.daily_calorie_goal_kcal`, `Perfil.protein_goal_g`, `Perfil.carbohydrate_goal_g`, `Perfil.fat_goal_g`.
- [X] T013 [US1] Implementar registro, login, refresh y logout JWT en `backend/accounts/api.py` conforme a [contracts/api-v1.md](./contracts/api-v1.md), incluyendo cookie HttpOnly, CSRF, revocación y respuestas sin hash de contraseña.
- [X] T014 [US1] Implementar `GET/PUT /profiles/me` en `backend/accounts/api.py`, derivando siempre la cuenta del JWT y devolviendo perfil incompleto sin metas ficticias.
- [X] T015 [US1] Implementar registro/login, manejo de access token en memoria y cierre de sesión en `frontend/src/auth/AuthProvider.jsx`, `frontend/src/auth/LoginForm.jsx` y `frontend/src/auth/RegisterForm.jsx`.
- [X] T016 [US1] Implementar onboarding y edición de perfil/metas en `frontend/src/features/profile/ProfileForm.jsx` y `frontend/src/features/profile/ProfileGoals.jsx`, con validaciones y mensajes en español (Perú).

**Checkpoint**: La historia permite crear cuenta, iniciar sesión y gestionar un perfil privado con metas correctas.

---

## Phase 4: User Story 2 - Registrar comidas y consultar alimentos (Priority: P1)

**Goal**: Buscar alimentos de referencia con su procedencia declarada y registrar comidas con macros proporcionales.

**Independent Test**: Buscar un alimento seed, registrar 150 g en una categoría y verificar 1.5 veces los valores por 100 g; editar y borrar el registro y confirmar los nuevos totales.

### Implementation for User Story 2

- [X] T017 [US2] Crear modelos y migraciones de alimento, comida e ítems en `backend/nutrition/models.py` y `backend/nutrition/migrations/`; aplicar [data-model.md](./data-model.md): `AlimentoReferencia.source_code`, `AlimentoReferencia.name`, `AlimentoReferencia.category`, `AlimentoReferencia.kcal_100g`, `AlimentoReferencia.protein_100g`, `AlimentoReferencia.carbohydrate_100g`, `AlimentoReferencia.fat_100g`, `AlimentoReferencia.source_edition`, `AlimentoReferencia.source_reference`; `Comida.owner`, `Comida.date`, `Comida.category`, `Comida.created_at`; `ComidaItem.meal`, `ComidaItem.food`, `ComidaItem.grams`, `ComidaItem.kcal_total`, `ComidaItem.protein_total_g`, `ComidaItem.carbohydrate_total_g`, `ComidaItem.fat_total_g`.
- [X] T018 [P] [US2] Crear y cargar desde `backend/core/data/alimentos_pe.json` exactamente 40 alimentos comunes con estimaciones nutricionales generales por 100 g y procedencia claramente identificada; mantener el archivo ignorado por Git y ejecutar `seed_tpca --file` en desarrollo.
  - Alcance: la carga local de estimaciones solicitada no equivale a datos TPCA verificados ni cumple por sí sola el requisito oficial de FR-006/Principio IV. Para producción, reemplazarla por un dataset TPCA cuya incorporación esté autorizada; no presentar estas estimaciones como valores oficiales.
- [X] T019 [US2] Implementar el comando repetible `python manage.py seed_tpca` en `backend/core/management/commands/seed_tpca.py`, haciendo upsert por código TPCA sin duplicar ni borrar otros registros.
- [X] T020 [US2] Implementar en `backend/nutrition/services.py` búsqueda normalizada, cálculo proporcional de kcal/macros y snapshots históricos al guardar o editar ítems de comida.
- [X] T021 [US2] Implementar búsqueda de alimentos y CRUD de comidas/items en `backend/nutrition/api.py`, con filtros por fecha, validación de categorías y scope por propietario conforme a [contracts/api-v1.md](./contracts/api-v1.md).
- [X] T022 [US2] Implementar búsqueda rápida y detalle de alimentos TPCA en `frontend/src/features/foods/FoodSearch.jsx` y `frontend/src/features/foods/FoodResult.jsx`.
- [X] T023 [US2] Implementar registro, edición, eliminación y totales de Desayuno/Almuerzo/Cena/Snack en `frontend/src/features/meals/MealForm.jsx` y `frontend/src/features/meals/MealList.jsx`.

**Checkpoint**: Usuario autenticado busca alimentos con fuente declarada y mantiene registros de comida con totales actualizados.

---

## Phase 5: User Story 3 - Registrar ejercicio y revisar el balance diario (Priority: P1)

**Goal**: Registrar fuerza/cardio y mostrar un dashboard diario con saldo y macros.

**Independent Test**: Con comida del día registrada, guardar cardio con estimación, comprobar `meta + ejercicio - consumo`; guardar fuerza sin estimación y confirmar que no se inventa gasto.

### Implementation for User Story 3

- [X] T024 [US3] Crear modelos y migraciones de sesiones/detalles en `backend/training/models.py` y `backend/training/migrations/`; aplicar [data-model.md](./data-model.md): `SesionEjercicio.owner`, `SesionEjercicio.date`, `SesionEjercicio.kind`, `SesionEjercicio.estimated_kcal`, `DetalleFuerza.exercise_name`, `ConjuntoFuerza.sets`, `ConjuntoFuerza.repetitions`, `ConjuntoFuerza.weight_kg`, `DetalleCardio.duration_minutes`.
- [X] T025 [US3] Implementar validación y operaciones de sesiones en `backend/training/services.py`, conservando estimación opcional de fuerza y estimación requerida para cardio según [data-model.md](./data-model.md) `SesionEjercicio.estimated_kcal` y `DetalleCardio.duration_minutes`.
- [X] T026 [US3] Implementar listado/creación/edición/eliminación de ejercicios en `backend/training/api.py`, siempre por usuario propietario y fecha local, conforme a `contracts/api-v1.md`.
- [X] T027 [US3] Implementar proyección y endpoint del dashboard en `backend/dashboard/services.py` y `backend/dashboard/api.py`; resolver según [data-model.md](./data-model.md) `ResumenDiario.date`, `ResumenDiario.daily_calorie_goal_kcal`, `ResumenDiario.consumed_kcal`, `ResumenDiario.exercise_kcal`, `ResumenDiario.remaining_kcal`, `ResumenDiario.protein.goal_g`, `ResumenDiario.protein.consumed_g`, `ResumenDiario.protein.remaining_g`, `ResumenDiario.carbohydrate.goal_g`, `ResumenDiario.carbohydrate.consumed_g`, `ResumenDiario.carbohydrate.remaining_g`, `ResumenDiario.fat.goal_g`, `ResumenDiario.fat.consumed_g` y `ResumenDiario.fat.remaining_g` desde comidas, ejercicio y Perfil.
- [X] T028 [US3] Implementar registro e historial de fuerza/cardio en `frontend/src/features/training/ExerciseForm.jsx` y `frontend/src/features/training/ExerciseList.jsx`.
- [X] T029 [US3] Implementar dashboard mobile-first y barras de macros en `frontend/src/features/dashboard/DailyDashboard.jsx` y `frontend/src/features/dashboard/MacroProgress.jsx`, mostrando meta, consumo, ejercicio y saldo por separado.

**Checkpoint**: Comidas y actividad se reflejan en el saldo del día; GET base no se mezcla con ejercicio.

---

## Phase 6: User Story 4 - Registrar peso y revisar progreso (Priority: P2)

**Goal**: Mantener pesajes históricos, sincronizar el más reciente y visualizar progreso.

**Independent Test**: Registrar pesajes en fechas distintas, confirmar orden y referencia de peso meta; editar/eliminar el más reciente y verificar sincronización de peso y metas.

### Implementation for User Story 4

- [X] T030 [US4] Crear modelo/migración de pesajes en `backend/progress/models.py` y `backend/progress/migrations/`; aplicar [data-model.md](./data-model.md): `Pesaje.owner`, `Pesaje.measurement_date`, `Pesaje.weight_kg`, `Pesaje.created_at` y desempate por fecha de registro.
- [X] T031 [US4] Implementar en `backend/progress/services.py` selección del pesaje más reciente, sincronización de `Perfil.current_weight_kg` y recálculo de metas al crear/editar/eliminarlo según [data-model.md](./data-model.md) `Pesaje.weight_kg` y `Perfil.current_weight_kg`.
- [X] T032 [US4] Implementar listado/creación/edición/eliminación de pesajes en `backend/progress/api.py`, limitando consulta al usuario y devolviendo datos cronológicos.
- [X] T033 [US4] Implementar formulario y gráfico de progreso con Recharts en `frontend/src/features/progress/WeighInForm.jsx` y `frontend/src/features/progress/WeightProgressChart.jsx`.

**Checkpoint**: El historial y peso actual del perfil permanecen sincronizados según la fecha de medición.

---

## Phase 7: User Story 5 - Pedir recomendaciones al asistente (Priority: P2)

**Goal**: Responder consultas con perfil y resumen diarios del usuario, considerando alergias y contexto.

**Independent Test**: Consultar con alergias, rutina y calorías restantes; confirmar que el contexto es del propietario autenticado y que una falla del proveedor se informa sin respuesta ficticia.

### Implementation for User Story 5

- [X] T034 [US5] Crear modelos y migraciones de conversaciones en `backend/assistant/models.py` y `backend/assistant/migrations/`; aplicar [data-model.md](./data-model.md): `Conversacion.owner`, `Conversacion.created_at`, `Conversacion.updated_at`, `MensajeAsistente.conversation`, `MensajeAsistente.role`, `MensajeAsistente.content`, `MensajeAsistente.created_at`.
- [X] T035 [US5] Implementar cliente Gemini y servicio de contexto en `backend/assistant/services.py`, leyendo `GEMINI_API_KEY` del entorno y obteniendo Perfil/ResumenDiario desde el usuario autenticado; no aceptar contexto autoritativo del cliente ni filtrar secretos.
- [X] T036 [US5] Implementar chat, lectura y eliminación de historial propio en `backend/assistant/api.py`, devolviendo errores españoles explícitos cuando Gemini no esté disponible, según `contracts/api-v1.md`.
- [X] T037 [US5] Implementar interfaz de chat y estados de carga/error en `frontend/src/features/assistant/AssistantChat.jsx`, manteniendo mensajes privados y mostrando límites de orientación médica.

**Checkpoint**: El chat usa el perfil completo, alergias y saldo real del usuario autenticado.

---

## Phase 8: Tests & Polish (Cross-Cutting Validation)

**Purpose**: Ejecutar al final las pruebas solicitadas, validar contratos, seguridad, rendimiento y quickstart.

- [X] T038 [P] Añadir pruebas de fórmulas, límites y recálculo de perfil en `backend/tests/test_calculations.py`, cubriendo Mifflin-St Jeor, factores laborales, déficit/piso y metas de macros.
- [X] T039 [P] Añadir pruebas de conteo exacto, procedencia e idempotencia del seed en `backend/tests/test_seed_tpca.py`, verificando `AlimentoReferencia.source_code`, `AlimentoReferencia.kcal_100g` y `AlimentoReferencia.source_reference`.
- [X] T040 [P] Añadir pruebas de registro/login/refresh, perfil y aislamiento entre cuentas en `backend/tests/test_accounts_api.py` y `backend/tests/test_owner_isolation.py`.
- [X] T041 [P] Añadir pruebas API de búsqueda, comidas, snapshots y totales en `backend/tests/test_nutrition_api.py`, incluyendo acceso con IDs de otra cuenta.
- [X] T042 [P] Añadir pruebas de fuerza/cardio, saldo y dashboard en `backend/tests/test_training_dashboard.py`, incluidos registros sin estimación calórica.
- [X] T043 [P] Añadir pruebas de fechas, orden, desempate y sincronización de perfil en `backend/tests/test_progress_api.py`.
- [X] T044 [P] Añadir pruebas del contexto completo, protección por propietario y errores Gemini en `backend/tests/test_assistant_context.py`.
- [X] T045 [P] Añadir pruebas de auth/onboarding y mensajes en español en `frontend/src/auth/AuthProvider.test.jsx` y `frontend/src/features/profile/ProfileForm.test.jsx`.
- [X] T046 [P] Añadir pruebas de búsqueda, gramos, comidas y actualización de totales en `frontend/src/features/foods/FoodSearch.test.jsx` y `frontend/src/features/meals/MealForm.test.jsx`.
- [X] T047 [P] Añadir pruebas de formularios de ejercicio y estados del dashboard en `frontend/src/features/training/ExerciseForm.test.jsx` y `frontend/src/features/dashboard/DailyDashboard.test.jsx`.
- [X] T048 [P] Añadir pruebas de orden del historial y render del gráfico en `frontend/src/features/progress/WeightProgressChart.test.jsx`.
- [X] T049 [P] Añadir pruebas de contexto, estados de espera/falla y límites de chat en `frontend/src/features/assistant/AssistantChat.test.jsx`.
- [X] T050 Ejecutar `python manage.py test --keepdb --noinput`, `npm run test` y `npm run build`; corregir fallas en `backend/tests/`, `frontend/src/` y scripts de `frontend/package.json`.
- [X] T051 Recorrer escenarios de [quickstart.md](./quickstart.md) con PostgreSQL, validar rutas de [contracts/api-v1.md](./contracts/api-v1.md), aislamiento de dos cuentas, carga local de 40 alimentos y estados de UX; documentar resultados y límites de datos en `specs/001-calorie-progress-tracker/quickstart.md`.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001–T004. T003 puede ejecutarse en paralelo con T001–T002; T004 requiere T003.
- **Foundational (Phase 2)**: T005–T010 requieren la configuración inicial; bloquean todas las historias.
- **User Stories (Phase 3+)**: comienzan tras Foundation y siguen prioridad/dependencias indicadas debajo.
- **Tests & Polish (Phase 8)**: T038–T049 requieren terminadas las historias; T050 requiere todas las pruebas; T051 requiere gates automatizados aprobados.

### User Story Dependencies

- **US1 (P1)**: después de Foundation; base independiente para cuentas, perfil y metas.
- **US2 (P1)**: después de US1 para usar cuentas/permisos; contiene catálogo y `seed_tpca` antes de la UI de comidas.
- **US3 (P1)**: después de US2 porque el dashboard agrega las comidas.
- **US4 (P2)**: requiere US1 para sincronizar Perfil; está ordenada después de US3 por prioridad, aunque su backend puede desarrollarse en paralelo con US2/US3 tras US1 si se separan archivos.
- **US5 (P2)**: requiere US1 y el resumen/calorías de US3; debe usar alimentos de US2 para recomendaciones contextuales.

### Within Each User Story

- Completar modelos/migraciones y servicios de backend antes de endpoints.
- Completar endpoints antes de integrar la UI de esa historia.
- Las pruebas se ejecutan en la fase final por el orden solicitado; cada historia incluye su criterio de prueba independiente.
- Todo cambio de datos debe aplicar el scope del propietario autenticado.

### Dependency Graph

```text
Setup -> Foundation -> US1 -> US2 -> US3 -> US5
                         \-> US4
US1, US2, US3, US4, US5 -> Tests/Polish
```

### Parallel Opportunities

- T001/T002 (base backend) y T003 (scaffold frontend) operan sobre archivos distintos; T004 espera a T003.
- T018 (dataset TPCA) puede prepararse en paralelo con T017 (modelos); T019 espera a ambos.
- US4 puede separarse tras US1 porque no requiere comidas ni dashboard.
- En Phase 8, las pruebas backend por dominio T038–T044 y las pruebas frontend T045–T049 usan archivos distintos y pueden prepararse en paralelo después de la implementación.

## Parallel Examples per User Story

```text
US1: T038 (cálculos backend) || T040 (API/aislamiento backend) || T045 (auth/perfil UI)
US2: T039 (seed backend) || T041 (comidas API) || T046 (búsqueda/comidas UI)
US3: T042 (ejercicio/dashboard API) || T047 (ejercicio/dashboard UI)
US4: T043 (pesajes API) || T048 (gráfico UI)
US5: T044 (contexto Gemini API) || T049 (chat UI)
```

## Implementation Strategy

### MVP First

1. Completar Setup y Foundation con PostgreSQL y JWT.
2. Completar US1 para registro, perfil y metas calculadas.
3. **MVP mínimo**: validar US1; para un MVP útil de seguimiento nutricional, agregar US2 y US3 (seed, comidas, ejercicio y dashboard).
4. Completar US4/US5 después, conservando pruebas de aislamiento y fórmulas.

### Incremental Delivery

1. Setup + Foundation -> contratos y acceso base listos.
2. US1 -> cuentas/perfiles/metas; probar criterio independiente.
3. US2 -> alimentos de referencia con procedencia declarada y comidas; probar proporcionalidad e idempotencia del seed.
4. US3 -> ejercicio y dashboard; probar saldo sin alterar GET base.
5. US4 -> pesajes y gráfico.
6. US5 -> asistente contextual, con fallos explícitos del proveedor.
7. Phase 8 -> pruebas automatizadas y quickstart con PostgreSQL.

## Notes

- [P] solo indica tareas ejecutables en paralelo en archivos distintos; no implica que deban integrarse antes de sus dependencias.
- Las tareas con modelo citan [data-model.md](./data-model.md) y cada campo restringido mediante `Entidad.campo`.
- Todos los endpoints deben permanecer bajo `/api/v1/`; no crear fallback SQLite.
- No versionar `DATABASE_URL`, `SECRET_KEY` ni `GEMINI_API_KEY`.
