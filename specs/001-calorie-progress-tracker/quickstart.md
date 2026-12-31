# Quickstart y validación: RetoFit PE

Guía de validación una vez implementado el plan. Ejecutar los comandos desde la raíz del
repositorio en PowerShell. No usa SQLite: se requiere PostgreSQL local.

## Prerrequisitos

- Python 3.12 o superior.
- Node.js LTS y npm.
- PostgreSQL iniciado, con base y usuario de desarrollo creados.
- Una `GEMINI_API_KEY` para probar chat real; las pruebas automatizadas simulan Gemini.

## Preparar backend

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env
notepad backend\.env
Set-Location backend
python manage.py check
python manage.py migrate
python manage.py seed_tpca --file "core\data\alimentos_pe.json"
python manage.py test --keepdb --noinput
```

En `backend\.env`, reemplazar `SECRET_KEY` y `DATABASE_URL` por valores locales de
PostgreSQL; `GEMINI_API_KEY` puede permanecer vacío hasta habilitar el asistente. El
archivo `.env` está ignorado por Git; conservar solo `.env.example` en el repositorio.
`alimentos_pe.json` es un archivo local ignorado por Git con estimaciones nutricionales
aproximadas para desarrollo; no son valores TPCA y no deben presentarse como datos oficiales.
Para producción, proporciona con `--file` un dataset de 40 registros TPCA cuya
incorporación esté autorizada. El comando conserva la procedencia declarada, valida la
cantidad y no borra registros ajenos al seed. Consulta el formato y esta distinción en
`backend/core/data/README.md`. Resultado esperado: migraciones finalizadas, seed
idempotente y suite Django aprobada usando PostgreSQL. `--keepdb` reutiliza la base de
pruebas si ya existe y evita pedir confirmación interactiva para reemplazarla.

## Preparar frontend

En una segunda terminal desde la raíz:

```powershell
Set-Location frontend
npm install
$env:VITE_API_BASE_URL = "http://localhost:8000/api/v1"
npm run test
npm run build
npm run dev
```

Resultado esperado: pruebas frontend y build correctos; Vite muestra una URL local. Solo
la URL pública de API puede usar prefijo `VITE_`; `GEMINI_API_KEY` y secretos nunca deben
estar disponibles para el bundle.

Iniciar la API desde la terminal backend:

```powershell
python manage.py runserver
```

## Recorridos de validación

1. **Cuenta y perfil**: registrar dos cuentas; completar el perfil de una; verificar
   TMB, GET, metas y piso de 1500 kcal. Confirmar que la segunda cuenta no ve ese perfil.
2. **Catálogo y comida**: buscar un alimento seed; registrar 150 g en Desayuno; verificar
   que kcal/macros equivalen a 1.5 veces los valores de 100 g; editar y borrar la fila.
3. **Ejercicio y balance**: guardar cardio con duración y kcal estimadas; comprobar
   `saldo = meta + ejercicio - consumo`. Guardar fuerza sin estimación y confirmar que no
   se inventan calorías.
4. **Pesajes**: registrar dos fechas, revisar el orden y la meta en progreso; editar o
   borrar el pesaje más reciente y confirmar que el perfil recalcula desde el siguiente.
5. **Dashboard móvil**: consultar el día sin registros y luego de agregar comida/ejercicio;
   verificar estados vacíos, barras de macros, textos españoles y actualización en menos
   de 2 s en condiciones normales.
6. **Aislamiento**: repetir lectura, edición y eliminación usando la otra cuenta; cada
   ID ajeno debe quedar inaccesible sin filtrar existencia ni alterar datos.
7. **Asistente**: con perfil completo y alergia registrada, consultar recomendaciones;
   verificar que el servidor adjunta profesión, rutina, alergias, pesos y resumen diario.
   Probar además proveedor simulado no disponible y respuesta de error en español.

## Comandos de validación esperados

- Backend: `python manage.py test` desde `backend/`.
- Frontend: `npm run test` y `npm run build` desde `frontend/`.
- Manual: verificar contrato de [api-v1.md](./contracts/api-v1.md) y modelo de
  [data-model.md](./data-model.md).

## Resultados de validación local

Validación automatizada ejecutada el 29 de diciembre de 2026:

- Migraciones de `progress` y `assistant` aplicadas; `makemigrations --check --dry-run`
  informó que no quedan cambios pendientes.
- `python manage.py check`: sin problemas.
- `python manage.py seed_tpca --file "core\data\alimentos_pe.json"` cargó 40 registros
  locales con códigos `EST-GEN-*`; son estimaciones, no valores TPCA oficiales.
- Backend: 27 pruebas aprobadas con `python manage.py test --keepdb --noinput`.
- Frontend: 16 pruebas aprobadas; `npm run lint` y `npm run build` correctos.
- La ejecución simple de `python manage.py test` encontró una base temporal
  `test_neondb` ya existente e intentó solicitar confirmación interactiva; se reutilizó
  la base existente con `--keepdb --noinput`, sin borrarla.
- Las pruebas cubren fórmulas, permisos entre cuentas, pesajes, contexto y errores
  simulados de Gemini, búsqueda, dashboard y flujos principales del frontend. La clave
  real de Gemini no se usó; tampoco se midieron objetivos de latencia con una carga
  estadística de producción ni se hizo una evaluación clínica de recomendaciones.
