# Modelo de datos: RetoFit PE

Este modelo define datos y límites de propiedad, no código ni migraciones. Todos los
registros de salud y actividad pertenecen a una cuenta; la API deriva esa cuenta del JWT,
nunca de un `user_id` recibido en el cuerpo.

## Entidades

### Cuenta

- `id`: identificador interno.
- `email`: correo requerido, normalizado y único para inicio de sesión.
- `password_hash`: contraseña gestionada mediante el sistema de hash y validación de
  Django; nunca se expone por API.
- `is_active`: estado de cuenta.
- `created_at`, `updated_at`: fechas de creación/actualización.
- Relación uno a uno con Perfil; relación uno a muchos con comidas, sesiones, pesajes y
  conversaciones.
- El correo es el identificador de acceso elegido para el registro.

### Perfil

- `user`: cuenta propietaria, relación uno a uno y requerida.
- `full_name`: nombre completo requerido, máximo 200 caracteres.
- `sex`: requerido; valores `hombre` o `mujer` para seleccionar la ecuación Mifflin-St Jeor.
- `age`: entero requerido de 18 a 120, coherente con el alcance adulto.
- `height_cm`: requerido, decimal positivo de 100 a 250 cm.
- `current_weight_kg`, `goal_weight_kg`: requeridos, decimales positivos de 25 a 500 kg.
- `profession`: requerido, máximo 120 caracteres.
- `work_activity_level`: requerido; `sedentario`, `ligero`, `moderado` o `intenso`.
- `gym_days_per_week`: entero requerido de 0 a 7.
- `allergies_restrictions`: texto requerido, puede estar vacío, máximo 2000 caracteres.
- `routine_notes`: texto requerido, puede estar vacío, máximo 4000 caracteres.
- `bmr_kcal`, `base_tdee_kcal`, `daily_calorie_goal_kcal`, `protein_goal_g`,
  `carbohydrate_goal_g`, `fat_goal_g`: valores decimales calculados no negativos; no son
  entrada autoritativa del cliente.
- `is_complete`: estado derivado de presencia/validación de los datos obligatorios.
- Campos de perfil y metas permanecen incompletos hasta que el onboarding reciba todos los
  valores requeridos; no exponer metas parciales como válidas.
- Al guardar cambios relevantes, recalcular valores en una única transacción de dominio.

### AlimentoReferencia

- `source_code`: código estable TPCA requerido y único.
- `name`: nombre requerido, máximo 200 caracteres.
- `category`: categoría de catálogo requerida, máximo 100 caracteres.
- `kcal_100g`, `protein_100g`, `carbohydrate_100g`, `fat_100g`: decimales no negativos
  por 100 g de peso neto comestible.
- `source_edition`: edición o procedencia declarada requerida, máximo 100 caracteres.
- `source_reference`: página/ficha de procedencia requerida, máximo 200 caracteres.
- El catálogo de producción requiere exactamente 40 entradas comunes verificadas contra
  TPCA. Para desarrollo local se permite el archivo ignorado `core/data/alimentos_pe.json`
  con estimaciones generales; cada registro debe identificarse como no TPCA y no cuenta
  como cumplimiento del catálogo oficial. El seed actualiza por código estable y no
  elimina alimentos ajenos al seed.

### Comida y ComidaItem

- **Comida**: `owner` requerido, `date` requerido en hora local de Lima, `category`
  requerida con valores `Desayuno`, `Almuerzo`, `Cena` o `Snack`, `created_at`.
- **ComidaItem**: `meal` y `food` requeridos, `grams` decimal mayor que cero; snapshots
  decimales no negativos `kcal_total`, `protein_total_g`, `carbohydrate_total_g` y
  `fat_total_g` del alimento al registrar la porción.
- Totales por fila se calculan proporcionalmente: valor por 100 g × gramos / 100.
- Sumas por día se derivan de filas vigentes; editar o borrar una fila actualiza el
  resumen. El snapshot evita que una actualización futura de TPCA altere comidas pasadas.

### SesionEjercicio

- `owner`, `date` (hora local de Lima) y `kind` (`fuerza` o `cardio`) requeridos;
  `weight_unit` (`kg`/`lb`) por defecto kg, `intensity` (`light`/`moderate`/`vigorous`)
  por defecto moderate, `cardio_activity` opcional y duración decimal opcional.
- `estimated_kcal` se calcula con MET y el peso actual del Perfil cuando se deja vacío o
  se selecciona modo automático; en modo manual se conserva el valor proporcionado.
- **DetalleFuerza**: `exercise_name` requerido (máximo 120 caracteres) y al menos un
  conjunto. **ConjuntoFuerza**: `sets` y `repetitions` enteros positivos; el peso se
  normaliza y almacena en kg aunque se registre en lb.
- Fuerza sin duración usa `sets * (1.8 + 0.06 * repetitions)`. Sus MET base son 3.5,
  5.0 o 6.0 según intensidad, con +0.4 cuando alguna carga alcanza la mitad del peso
  corporal. Cardio usa MET por actividad e intensidad.
- Cardio asigna MET base 3.5/5/6/8/10 a caminata/elíptica/ciclismo/correr/saltar cuerda;
  la intensidad escala esos MET por 0.75/1/1.25. Todas las kcal usan
  `MET * 3.5 * peso_corporal_kg / 200 * duración_min`.
- Solo estimaciones no negativas se suman al saldo del día.

### Pesaje

- `owner` requerido, `measurement_date` requerida, `weight_kg` decimal positivo y
  `created_at`.
- Permite varios registros históricos. El peso actual del Perfil es el último por fecha
  de medición; si coinciden, desempatar por fecha de registro. Al editar o borrar el más
  reciente, recalcular a partir del siguiente; si no quedan pesajes, conservar el peso
  actual explícito del perfil.

### Conversacion y MensajeAsistente

- **Conversación**: `owner` requerido y fechas `created_at`, `updated_at`.
- **MensajeAsistente**: `conversation` requerida, `role` (`usuario` o `asistente`),
  `content` requerido (máximo 10000 caracteres) y `created_at`.
- Consultas históricas son privadas por propietario. No almacenar claves ni datos de
  autenticación en mensajes.
- Para cada respuesta, obtener el perfil completo y el resumen del día por la misma cuenta
  autenticada; no aceptar como autoritativos datos de contexto enviados por el cliente.

### ResumenDiario (proyección derivada)

No es fuente de verdad ni requiere persistencia inicial. Para fecha en `America/Lima`:

- `date`, `daily_calorie_goal_kcal`, `consumed_kcal`, `exercise_kcal`, `remaining_kcal`.
- `protein`, `carbohydrate`, `fat`: cada macro incluye `goal_g`, `consumed_g` y
  `remaining_g`.
- Calorías consumidas y macros: suma de comidas y snapshots de sus items.
- Calorías de gimnasio: suma de estimaciones disponibles de sesiones del día.
- Saldo: calorías objetivo del perfil + calorías estimadas de ejercicio - calorías
  consumidas.
- Mostrar por separado GET base, meta con déficit, y ejercicio para no mezclar sus
  significados.

## Reglas de integridad y estados

- Todo acceso a entidades privadas se filtra por cuenta propietaria; un ID ajeno se trata
  como no encontrado y no permite inferir existencia.
- La cuenta puede pasar de Perfil incompleto a completo; hasta entonces no se muestran
  metas como calculadas.
- Perfil completo actualizado -> recalcular TMB, GET y metas; nuevo pesaje más reciente ->
  sincronizar peso actual del Perfil y recalcular.
- Recalcular resumen diario al consultar, evitando totales duplicados en inserciones
  repetidas o al editar registros.
- Mantener `Decimal`/precisión fija para pesos, gramos y macros; redondear solo al
  presentar o al guardar resultados calculados de acuerdo con pruebas de dominio.
- Las restricciones de propiedad, campos requeridos, categorías y valores positivos se
  prueban en Django y en PostgreSQL cuando aplique.
