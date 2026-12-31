# Contrato HTTP: API v1

Todas las rutas, incluida salud, se publican bajo `/api/v1/`. JSON usa nombres de campo
`snake_case`, fechas `YYYY-MM-DD` y unidades explícitas. Respuestas y errores orientados al
usuario están en español (Perú). No se aceptan IDs de propietario en cuerpos de escritura.

## Convenciones

- Rutas privadas requieren `Authorization: Bearer <access_token>`.
- Access token breve vive en memoria del cliente; Axios agrega el encabezado mediante su
  interceptor. El refresh token se entrega en cookie `HttpOnly`, `SameSite=Lax` y `Secure`
  en producción. La aplicación se despliega en el mismo sitio para que el refresh cookie
  funcione sin abrir CORS a otros sitios. El cliente envía credenciales solo al origen API
  configurado.
- La renovación está protegida contra CSRF y rota/revoca refresh tokens. CORS permite el
  origen frontend explícito; no usar comodines con credenciales.
- Errores tienen forma `{ "error": { "code": "...", "message": "..." } }`. Mensajes de
  validación y autorización se muestran en español. Un recurso de otro usuario responde
  `404`, sin revelar su existencia.
- `400`: datos inválidos; `401`: falta/expiró autenticación; `403`: acción no autorizada;
  `404`: recurso no encontrado dentro del ámbito del usuario; `409`: conflicto de estado;
  `503`: servicio IA temporalmente no disponible.
- Todas las operaciones de lista admiten filtros de fecha/búsqueda documentados y límite
  razonable; siempre filtran por usuario si son datos privados.

## Endpoints

| Método y ruta | Auth | Entrada principal | Salida/efecto |
|---|---|---|---|
| `GET /api/v1/health` | Pública | — | Estado básico de API, sin secretos ni datos de usuario. |
| `POST /api/v1/auth/register` | Pública | `email`, `password`, `full_name` | Cuenta y perfil inicial incompleto; nunca devuelve hash de contraseña. |
| `POST /api/v1/auth/login` | Pública | `email`, `password` | `access_token`, expiración y perfil mínimo; cookie refresh protegida. |
| `POST /api/v1/auth/refresh` | Cookie + CSRF | Cookie refresh | Access token renovado; rota cookie si está habilitada la rotación. |
| `POST /api/v1/auth/logout` | Cookie/Access | — | Revoca refresh actual y elimina cookie. |
| `GET /api/v1/profiles/me` | Sí | — | Perfil actual y metas calculadas o estado incompleto. |
| `PUT /api/v1/profiles/me` | Sí | Campos definidos en Perfil | Guarda perfil, recalcula TMB/GET/metas y devuelve valores vigentes. |
| `GET /api/v1/nutrition/foods?q=...&type=...&group_code=...` | Sí | Búsqueda, filtros y paginación | Catálogo TPCA de alimentos y platos preparados. |
| `GET /api/v1/nutrition/foods/{food_id}` | Sí | — | Detalle del alimento con macros, micronutrientes y porción de referencia. |
| `GET /api/v1/nutrition/meals?date=YYYY-MM-DD` | Sí | Fecha local | Comidas, items, cantidades y totales del usuario para ese día. |
| `POST /api/v1/nutrition/meals` | Sí | `date`, `category`, `items[{food_id, grams}]` | Crea comida y calcula snapshots/totales. |
| `POST /api/v1/nutrition/meals/from-recipe` | Sí | `recipe_id`, `servings_consumed`, `meal_type`, fecha/hora opcionales | Registra ingredientes y calcula automáticamente los nutrientes consumidos. |
| `PATCH /api/v1/nutrition/meals/{meal_id}` | Sí | Campos editables | Actualiza solo comida propia y devuelve nuevos totales. |
| `DELETE /api/v1/nutrition/meals/{meal_id}` | Sí | — | Elimina comida propia y recalcula proyección. |
| `GET /api/v1/nutrition/recipes` | Sí | — | Recetas base y recetas del usuario autenticado, con totales y porción. |
| `POST /api/v1/nutrition/recipes` | Sí | Nombre, porciones, notas e ingredientes | Crea receta propia con ingredientes individuales. |
| `GET /api/v1/nutrition/recipes/{recipe_id}` | Sí | — | Detalle de receta base o propia. |
| `PATCH /api/v1/nutrition/recipes/{recipe_id}` | Sí | Campos editables | Edita solo recetas propias y recalcula sus nutrientes. |
| `DELETE /api/v1/nutrition/recipes/{recipe_id}` | Sí | — | Elimina solo recetas propias. |
| `GET /api/v1/exercises?date=YYYY-MM-DD` | Sí | Fecha local | Sesiones y detalles de fuerza/cardio del usuario. |
| `POST /api/v1/exercises` | Sí | Tipo, fecha, detalles y kcal estimadas cuando existan | Crea sesión; gasto disponible se incorpora al saldo. |
| `PATCH /api/v1/exercises/{exercise_id}` | Sí | Campos editables | Actualiza sesión propia y saldo de esa fecha. |
| `DELETE /api/v1/exercises/{exercise_id}` | Sí | — | Elimina sesión propia y saldo de esa fecha. |
| `GET /api/v1/weigh-ins` | Sí | Rango opcional | Pesajes cronológicos del usuario. |
| `POST /api/v1/weigh-ins` | Sí | `date`, `weight_kg` | Registra pesaje; si es el más reciente actualiza perfil y metas. |
| `PATCH /api/v1/weigh-ins/{weigh_in_id}` | Sí | Fecha/peso | Corrige pesaje propio y sincroniza peso actual si corresponde. |
| `DELETE /api/v1/weigh-ins/{weigh_in_id}` | Sí | — | Borra pesaje propio y sincroniza el último restante. |
| `GET /api/v1/dashboard/daily?date=YYYY-MM-DD` | Sí | Fecha local | Meta, consumidas, quemadas, saldo y macros del usuario. |
| `GET /api/v1/assistant/sessions` | Sí | — | Lista de chats persistentes del usuario autenticado. |
| `POST /api/v1/assistant/sessions` | Sí | `title` opcional | Crea una conversación vacía. |
| `PATCH /api/v1/assistant/sessions/{id}` | Sí | `title` | Renombra una conversación propia. |
| `DELETE /api/v1/assistant/sessions/{id}` | Sí | — | Elimina conversación y mensajes propios. |
| `GET /api/v1/assistant/sessions/{id}/messages` | Sí | — | Historial cronológico de una conversación propia. |
| `POST /api/v1/assistant/sessions/{id}/messages` | Sí | `message` | Persiste turno usuario/asistente y devuelve ambos mensajes. |

## Esquemas esenciales

### Perfil

`full_name`, `sex`, `age`, `height_cm`, `current_weight_kg`, `goal_weight_kg`,
`profession`, `work_activity_level`, `gym_days_per_week`, `allergies_restrictions`,
`routine_notes`. Respuesta agrega `bmr_kcal`, `base_tdee_kcal`, `daily_calorie_goal_kcal`,
`protein_goal_g`, `carbohydrate_goal_g`, `fat_goal_g` y `is_complete`.

### Comida

`category` solo acepta `Desayuno`, `Almuerzo`, `Cena`, `Snack`; `items` requiere un
`food_id` y `grams > 0`. El servidor calcula nutrientes a partir de TPCA por 100 g y no
confía en totales enviados por el cliente.

### Ejercicio

- Fuerza: lista de ejercicios con series, repeticiones y `weight` en la unidad indicada
  por `weight_unit` (`kg` o `lb`). Las libras se convierten a kg en el servidor y la API
  devuelve tanto `weight` en la unidad de la sesión como `weight_kg` normalizado.
- Intensidad acepta `light`, `moderate` o `vigorous`. Cardio requiere duración y una
  actividad (`walking`, `elliptical`, `cycling`, `running`, `jump_rope`) para estimar kcal.
- `calorie_mode` acepta `automatic` o `manual`. El modo automático o un valor de kcal
  vacío calcula el gasto con el peso actual del perfil y MET; una kcal enviada en modo
  manual se conserva. Fuerza sin duración usa `sets * (1.8 + 0.06 * repetitions)`.
- Cardio usa MET base 3.5, 5, 6, 8 y 10 respectivamente por actividad; intensidad
  multiplica el MET por 0.75, 1 o 1.25. Las kcal siguen
  `MET * 3.5 * current_weight_kg / 200 * duration_minutes`.
- Las calorías calculadas o ingresadas se suman una vez al resumen de la fecha local.

### Dashboard

Respuesta contiene `date`, `daily_calorie_goal_kcal`, `consumed_kcal`, `exercise_kcal`,
`remaining_kcal`, y macros con `{ goal_g, consumed_g, remaining_g }`. El saldo se calcula
como meta diaria + gasto estimado - consumo; la respuesta distingue GET base y meta con
déficit.

### Asistente

`ChatSession` y `ChatMessage` siempre se consultan dentro del usuario autenticado. Los
mensajes usan roles `user`/`assistant`; cada respuesta guarda `model_used`. El servidor
envía al proveedor los últimos 16 mensajes como historial multi-turno, más el mensaje
actual, y coloca el perfil vigente y el resumen diario en `system_instruction`. El primer
turno genera un título breve desde el mensaje del usuario. Gemini usa timeout de 15 s y
mantiene fallback `gemini-3.8-flash` → `gemini-3.5-flash-lite`; si no está disponible,
responde `503` en español sin guardar un turno parcial.
