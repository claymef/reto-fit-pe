# Investigación técnica: RetoFit PE

**Fecha**: 2026-12-29

## Decisiones

### Persistencia PostgreSQL y configuración

- **Decisión**: PostgreSQL es el único motor en desarrollo, pruebas e integración. Leer
  `DATABASE_URL` y validar el esquema PostgreSQL; usar `python-dotenv` únicamente para
  cargar configuración local no versionada. Analizar la URL con `urllib.parse` de la
  biblioteca estándar y probar credenciales codificadas y parámetros admitidos.
- **Racional**: Mantiene el stack constitucional, la misma semántica entre entornos y
  evita agregar un parser de URL o recurrir a SQLite.
- **Alternativas consideradas**: SQLite para pruebas rápidas (descartada por la decisión
  del usuario y por la constitución); añadir un parser de URL de terceros (no necesario
  para el alcance).

### Límites de dominio y API

- **Decisión**: Separar cuentas/perfil, nutrición, entrenamiento, progreso y asistente en
  apps Django; montar sus routers bajo un solo prefijo `/api/v1/`. Calcular metas y
  resúmenes en servicios de dominio reutilizables por API y pruebas.
- **Racional**: Permite probar los cálculos sin acoplarlos a la capa HTTP y hace explícito
  el versionado requerido.
- **Alternativas consideradas**: Un módulo monolítico de modelos y endpoints (menor
  separación, pero más difícil de mantener los límites de autorización y dominio).

### Autenticación y aislamiento

- **Decisión**: Usar `django-ninja-jwt`; entregar un access token de vida corta para que
  Axios lo envíe en `Authorization: Bearer`. Mantener el access token solo en memoria del
  frontend y el refresh token en cookie `HttpOnly`, `SameSite=Lax` y `Secure` en producción.
  La renovación usa una ruta protegida contra CSRF; CORS permite solo el origen frontend
  configurado y credenciales necesarias. Rotar y revocar refresh tokens mediante blacklist.
  Cada consulta comienza desde el usuario de la petición, y los IDs de otros usuarios se
  responden como no encontrados.
- **Racional**: Conserva el interceptor JWT solicitado y reduce la exposición de tokens
  persistentes a JavaScript. Django documenta sus controles de autenticación y CSRF; la
  documentación del paquete confirma su integración JWT con Django Ninja.
- **Alternativas consideradas**: Guardar refresh/access tokens en `localStorage` (descartado
  por su exposición a XSS); confiar solo en que el frontend oculte registros de otros
  usuarios (descartado por no ser un control de autorización).

### Cliente Gemini y datos personales

- **Decisión**: Instanciar el cliente `google-genai` en backend, leer `GEMINI_API_KEY`
  desde entorno y nunca publicar una variable sensible con prefijo `VITE_`. Antes de cada
  llamada, construir el contexto desde perfil y resumen diario del usuario autenticado;
  mantener la clave fuera de mensajes y respuestas. Cerrar el cliente y traducir errores
  transitorios a respuesta explícita en español, sin simular una recomendación exitosa.
- **Racional**: El SDK admite configuración por `GEMINI_API_KEY`; Vite advierte que las
  variables `VITE_*` se insertan en el bundle visible al cliente.
- **Alternativas consideradas**: Llamar Gemini directamente desde el navegador (descartado
  porque expondría credenciales y no permitiría asegurar el contexto de propietario).
- **Nota de modelo**: No se fija un identificador de modelo en el contrato; seleccionar un
  modelo Gemini vigente al implementar y probarlo con datos sintéticos. Se seleccionó
  `gemini-3.8-flash`, modelo estable listado en la documentación oficial al 29 de diciembre
  de 2026; su acceso Free Tier se debe revisar según disponibilidad y cuota de cada cuenta:
  https://aistudio.google.com/docs/models/gemini-3.8-flash
- **Derechos TPCA**: El Repositorio Institucional del INS identifica la edición digital
  2023 como la 11.ª edición y declara licencia CC BY-NC-ND 3.0 US. No se debe incorporar
  una copia derivada de sus filas al repositorio sin confirmar autorización. El seed
  admite un archivo externo de 40 registros verificables con uso autorizado.

### Catálogo TPCA y comando seed

- **Decisión**: Conservar por alimento un identificador estable de fuente, nombre, valores
  por 100 g comestibles y datos de edición/referencia que permitan auditar la fila. El
  comando `core/management/commands/seed_tpca.py` recibe por `--file` un archivo revisado,
  hace upsert por identificador estable y es repetible sin duplicar ni borrar datos ajenos
  al catálogo.
- **Racional**: La precisión y procedencia TPCA son requisitos de negocio; repetir el seed
  debe ser seguro en cada ambiente.
- **Alternativas consideradas**: Usar valores de ejemplo como sustituto del catálogo
  oficial (descartado por la constitución). La selección de las 40 filas y su verificación
  con una edición oficial TPCA se completa al preparar el dataset de producción; no existe
  un dataset TPCA de alimentos en el repositorio actual.
- **Desarrollo local**: `core/data/alimentos_pe.json` puede mantenerse ignorado por Git y
  cargarse expresamente como una muestra de 40 estimaciones generales etiquetadas como no
  TPCA. Esta alternativa no satisface FR-006 ni reemplaza el dataset oficial requerido
  para una versión de producción.

### Frontend y pruebas

- **Decisión**: Diseñar primero para móvil; dejar las clases sin prefijo como base móvil y
  aplicar breakpoints para pantallas mayores. Centralizar llamadas Axios y el interceptor
  de autorización, mantener estados de carga/vacío/error visibles y probar cálculos de
  presentación y flujos críticos con Vitest/React Testing Library.
- **Racional**: Tailwind documenta breakpoints mobile-first; Axios permite interceptar
  peticiones/respuestas; React organiza la interfaz en componentes.
- **Alternativas consideradas**: Duplicar llamadas por pantalla o diseñar primero para
  escritorio (aumenta divergencias y se aparta de los requisitos).

## Referencias consultadas

- Django 5.2, seguridad y CSRF: https://docs.djangoproject.com/en/5.2/topics/security/
- Django 5.2, autenticación: https://docs.djangoproject.com/en/5.2/topics/auth/
- Django Ninja JWT, integración de JWT: https://eadwincode.github.io/django-ninja-jwt/
- Google Gen AI SDK para Python, credenciales, cliente y cierre: https://googleapis.github.io/python-genai/
- Vite, variables de entorno y advertencia sobre secretos `VITE_*`: https://vite.dev/guide/env-and-mode
- Tailwind CSS, diseño responsive mobile-first: https://tailwindcss.com/docs/responsive-design
- Axios, interceptores: https://axios-http.com/docs/interceptors
- React, componentes y fundamentos: https://react.dev/learn
- PostgreSQL, restricciones de integridad: https://www.postgresql.org/docs/current/ddl-constraints.html
- INS, Tablas peruanas de composición de alimentos, 11.ª edición digital 2023:
  https://hdl.handle.net/20.500.14196/1773

## Incertidumbres resueltas para esta fase

- **SQLite local**: eliminado del plan tras la confirmación del usuario; PostgreSQL se usa
  también para pruebas.
- **Datos TPCA**: la referencia está definida por el usuario, pero aún no hay dataset ni
  edición/fichas en el repositorio. Antes de cargar las 40 filas, verificar cada valor y
  referencia contra la publicación oficial elegida; no es una decisión de tecnología ni
  bloquea el diseño de entidades.
- **Identificador Gemini**: elegir un modelo vigente al implementar; no afecta contratos
  ni esquema. La solicitud y los errores se prueban con el proveedor simulado.
