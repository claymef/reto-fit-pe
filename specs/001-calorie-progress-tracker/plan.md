# Implementation Plan: RetoFit PE

**Branch**: `001-calorie-progress-tracker` | **Date**: 2026-12-29 | **Spec**: [spec.md](./spec.md)

## Summary

Construir una aplicación web monorepo para dos o más cuentas aisladas que permita
gestionar perfiles, metas nutricionales, alimentos TPCA, comidas, ejercicio, pesajes y
recomendaciones contextuales. El backend Django 5 expondrá todos los recursos bajo
`/api/v1/`, calculará metas y saldos de manera centralizada y consultará Gemini usando
una clave disponible solo en el servidor. El frontend React/Vite ofrecerá flujos
mobile-first en español (Perú). Se usará PostgreSQL en todos los entornos; no habrá
fallback a SQLite, conforme a la decisión del usuario y a la constitución.

## Technical Context

**Language/Version**: Python 3.12+ para backend; JavaScript con módulos ES para React.

**Primary Dependencies**: Django 5, Django Ninja, django-ninja-jwt,
django-cors-headers, psycopg2-binary, python-dotenv, google-genai; React, Vite,
Tailwind CSS, Axios, Lucide React y Recharts. Vitest y React Testing Library se proponen
solo como herramientas de prueba del frontend.

**Storage**: PostgreSQL exclusivamente, configurado mediante `DATABASE_URL`; secretos
y configuración local desde entorno/.env, sin versionar credenciales. No usar SQLite.

**Testing**: Django TestCase para dominio y API; pruebas de integración con PostgreSQL
para aislamiento, restricciones y migraciones; Vitest/React Testing Library para UI;
compilación Vite como gate del frontend. Las llamadas a Gemini se simulan en pruebas
automatizadas y se validan en una prueba manual opcional con `GEMINI_API_KEY`.

**Target Platform**: Navegadores modernos en móvil y escritorio; servidor Python que
pueda conectarse al PostgreSQL configurado por entorno.

**Project Type**: Aplicación web en monorepo: SPA React y API Django Ninja.

**Performance Goals**: Búsqueda de alimentos en menos de 2 s para al menos el 95% de las
consultas en condiciones normales; dashboard actualizado en menos de 2 s luego de guardar
comida o ejercicio; registro y onboarding completables en menos de 5 min por al menos el
90% de usuarios de prueba.

**Constraints**: Todas las rutas de API comienzan con `/api/v1/`; autorización y consultas
de recursos se restringen al usuario autenticado; UI y errores en español (Perú); el
backend conserva la clave Gemini y no la expone al frontend; fórmulas, piso calórico,
proteína, TPCA y saldo siguen la constitución; no inventar valores TPCA ni gasto calórico.
Los orígenes CORS se limitan a los dominios explícitamente configurados.

**Scale/Scope**: MVP personal para el usuario y su hermano, con datos aislados por cuenta;
un catálogo de 40 alimentos TPCA iniciales, perfiles, comidas, sesiones de ejercicio,
pesajes, dashboard diario y conversaciones con IA.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Comprobación del plan | Estado |
|---|---|---|
| I. Stack tecnológico cerrado | Conserva Python 3.12+, Django 5, Django Ninja, PostgreSQL, React/Vite y las librerías indicadas; no se sustituye ningún componente aprobado. | PASS |
| II. Español (Perú) en la experiencia | UI, validaciones y errores API se redactan en español peruano; comentarios de código también deberán cumplirlo. | PASS |
| III. Aislamiento de datos y autenticación | JWT en rutas privadas; cada consulta se limita al usuario autenticado y los contratos exigen pruebas entre cuentas. | PASS |
| IV. Cálculos nutricionales basados en TPCA | Catálogo conserva fuente y base de 100 g comestibles; cálculos viven en servicios de dominio y tienen pruebas de fórmula. | PASS |
| V. Metas seguras y asistencia contextual | Aplica déficit/piso/proteína; el resumen y perfil completos se obtienen del usuario autenticado antes de llamar a Gemini. | PASS |
| Restricciones técnicas, seguridad y nutrición | `GEMINI_API_KEY` solo en backend; PostgreSQL en desarrollo y demás entornos; no hay fallback SQLite. | PASS |
| Flujo de desarrollo y control de calidad | Pruebas focalizadas cubren cálculos, permisos, integración de IA y cambios de contrato. | PASS |

**Gate pre-diseño**: PASS. El requisito inicial de fallback SQLite fue descartado tras
confirmar el usuario que PostgreSQL debe ser la única base de datos, en coherencia con la
constitución.

## Project Structure

### Documentation (this feature)

```text
specs/001-calorie-progress-tracker/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── api-v1.md
└── tasks.md
```

### Source Code (repository root)

```text
backend/
├── manage.py
├── requirements.txt
├── .env.example
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── api.py
├── dashboard/
│   ├── api.py
│   └── services.py
├── core/
│   ├── data/tpca_foods.json
│   └── management/commands/seed_tpca.py
├── accounts/
│   ├── models.py
│   ├── api.py
│   └── services.py
├── nutrition/
│   ├── models.py
│   ├── api.py
│   └── services.py
├── training/
│   ├── models.py
│   ├── api.py
│   └── services.py
├── progress/
│   ├── models.py
│   ├── api.py
│   └── services.py
├── assistant/
│   ├── models.py
│   ├── api.py
│   └── services.py
└── tests/
    ├── test_calculations.py
    ├── test_owner_isolation.py
    ├── test_api_v1.py
    └── test_assistant_context.py

frontend/
├── package.json
├── package-lock.json
├── .env.example
├── vite.config.js
└── src/
    ├── app/
    ├── api/
    ├── auth/
    ├── components/
    └── features/
        ├── profile/
        ├── foods/
        ├── meals/
        ├── training/
        ├── progress/
        ├── dashboard/
        └── assistant/
```

**Structure Decision**: Monorepo con backend Django organizado por áreas de dominio y
frontend React/Vite independiente. `core` contiene infraestructura transversal y el
comando requerido `seed_tpca`; los modelos nutricionales permanecen en `nutrition`.
La API agrega routers de cada área a un único punto versionado `/api/v1/`. La estructura
refleja los directorios vacíos actuales y no presupone código preexistente.

## Post-Design Constitution Check

| Control | Evidencia del diseño | Estado |
|---|---|---|
| PostgreSQL único | Technical Context y guía local usan `DATABASE_URL` PostgreSQL; no se documenta SQLite. | PASS |
| Seguridad y privacidad | Contratos detallan JWT, refresh protegido y aislamiento por propietario; modelo relaciona todos los registros con usuario. | PASS |
| Nutrición y metas | Modelo y contrato usan cálculos definidos, datos TPCA versionables y saldo diario derivado. | PASS |
| Contexto de IA | Endpoint obtiene el perfil completo y resumen solo de la cuenta autenticada; credencial queda en servidor. | PASS |
| Calidad e idioma | Quickstart y diseño definen pruebas de permisos/cálculos e interfaz/errores en español. | PASS |

**Gate post-diseño**: PASS. No se identifican violaciones constitucionales pendientes.
