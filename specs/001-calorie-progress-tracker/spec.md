# Feature Specification: Seguimiento de calorías y progreso personalizado

**Feature Branch**: `001-calorie-progress-tracker`

**Created**: 2026-12-29

**Status**: Draft

**Input**: User description: Aplicación web para que cada usuario registre alimentación, ejercicio y peso, consulte su balance diario y reciba recomendaciones personalizadas de un asistente IA.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Crear cuenta y configurar perfil (Priority: P1)

Como usuario, quiero crear una cuenta e ingresar de forma segura para registrar mis datos
personales y obtener metas diarias calculadas para mi perfil.

**Why this priority**: El perfil y el acceso individual son la base de las metas y del
resguardo de los registros personales.

**Independent Test**: Una persona crea una cuenta, completa el perfil, guarda los datos y
verifica que se muestran sus metas calculadas; una segunda cuenta no puede ver ni alterar
esos datos.

**Acceptance Scenarios**:

1. **Given** una persona sin cuenta, **When** completa el registro y luego inicia sesión,
   **Then** accede a su espacio personal.
2. **Given** un usuario que completa el onboarding con datos válidos, **When** guarda su
   perfil, **Then** ve sus valores de TMB, GET, calorías objetivo y metas de macros.
3. **Given** dos cuentas distintas, **When** una intenta abrir o modificar un registro de
   la otra, **Then** el acceso se deniega y los datos permanecen sin cambios.
4. **Given** un usuario con perfil existente, **When** modifica datos que afectan sus
   metas, **Then** el sistema vuelve a calcularlas y conserva sus registros históricos.

---

### User Story 2 - Registrar comidas y consultar alimentos (Priority: P1)

Como usuario, quiero buscar alimentos peruanos y registrar porciones para conocer las
calorías y macros que consumo durante el día.

**Why this priority**: El registro de comidas permite comparar el consumo con la meta
diaria y es parte central del seguimiento del déficit.

**Independent Test**: Un usuario encuentra un alimento del catálogo, lo agrega a una
comida con una cantidad en gramos y comprueba los valores nutricionales proporcionales.

**Acceptance Scenarios**:

1. **Given** el catálogo disponible, **When** el usuario busca por nombre, **Then** ve los
   alimentos coincidentes con sus valores por 100 g comestibles.
2. **Given** un alimento encontrado, **When** el usuario registra una cantidad en gramos
   dentro de Desayuno, Almuerzo, Cena o Snack, **Then** se calculan sus calorías y macros
   para esa cantidad y se actualizan los totales del día.
3. **Given** una comida ya registrada, **When** el usuario corrige la cantidad o elimina
   el alimento, **Then** los totales diarios se actualizan con el cambio.

---

### User Story 3 - Registrar ejercicio y revisar el balance diario (Priority: P1)

Como usuario, quiero registrar mis sesiones de gimnasio y ver cómo afectan mi saldo
calórico para ajustar mis decisiones del día.

**Why this priority**: El balance diario debe reflejar tanto las comidas como las calorías
registradas por ejercicio.

**Independent Test**: Un usuario registra comida y ejercicio en la misma fecha y verifica
que el dashboard muestra metas, consumo, ejercicio y saldo restante actualizados.

**Acceptance Scenarios**:

1. **Given** un usuario autenticado, **When** registra una sesión de fuerza con ejercicios,
   series, repeticiones y peso, **Then** la sesión aparece en su registro de ese día.
2. **Given** un usuario autenticado, **When** registra cardio con duración y calorías
   estimadas, **Then** la sesión aparece en su registro y sus calorías se suman al balance.
3. **Given** comidas y ejercicios del día, **When** abre el dashboard, **Then** ve la meta
   calórica, calorías consumidas, calorías quemadas en el gimnasio, saldo restante y barras
   de macros.
4. **Given** un cambio en una comida o ejercicio del día, **When** vuelve a consultar el
   dashboard, **Then** los totales y el saldo reflejan el cambio.

---

### User Story 4 - Registrar peso y revisar progreso (Priority: P2)

Como usuario, quiero guardar pesajes a lo largo del tiempo y visualizar su evolución
respecto a mi peso actual y mi meta.

**Why this priority**: El historial ayuda a evaluar tendencias y el avance hacia el objetivo
sin depender de una medición aislada.

**Independent Test**: Un usuario registra varios pesajes en fechas distintas y comprueba
que aparecen en orden cronológico en el gráfico de progreso.

**Acceptance Scenarios**:

1. **Given** un usuario con perfil, **When** registra su peso y fecha, **Then** el dato queda
   asociado a su historial personal y, si es el pesaje más reciente, actualiza su peso
   actual y las metas que dependen de él.
2. **Given** varios pesajes históricos, **When** consulta progreso, **Then** ve los puntos
   ordenados por fecha y la referencia de su peso meta; el más reciente determina su peso
   actual para los cálculos del perfil.
3. **Given** un peso registrado, **When** lo corrige o elimina, **Then** el historial y el
   gráfico muestran el estado actualizado.

---

### User Story 5 - Pedir recomendaciones al asistente (Priority: P2)

Como usuario, quiero conversar con un asistente que considere mi rutina, profesión,
alergias y balance actual para recibir ideas pertinentes de comida peruana y ejercicio.

**Why this priority**: La orientación contextual convierte los registros personales en
recomendaciones prácticas para el día.

**Independent Test**: Un usuario con perfil, alergias y registros diarios solicita una
recomendación y verifica que esta toma en cuenta su contexto y no propone alimentos
restringidos.

**Acceptance Scenarios**:

1. **Given** un perfil completo y un resumen del día, **When** el usuario consulta al
   asistente, **Then** recibe una respuesta que considera profesión, rutina, alergias,
   peso actual, peso meta y calorías restantes.
2. **Given** una alergia o restricción registrada, **When** el asistente propone comidas,
   **Then** evita recomendar explícitamente el alimento restringido y explica alternativas.
3. **Given** el asistente no está disponible, **When** el usuario envía una consulta,
   **Then** recibe un mensaje claro de indisponibilidad y puede conservar o reintentar su
   consulta sin que se alteren sus registros.
4. **Given** cualquier recomendación, **When** el usuario la consulta, **Then** se presenta
   como orientación general y no como diagnóstico o tratamiento médico.

### Edge Cases

- Si faltan datos obligatorios del perfil, el sistema identifica qué falta y no presenta
  metas como si fueran completas.
- Si el déficit de 1100 kcal llevaría la ingesta objetivo por debajo de 1500 kcal, prevalece
  el piso de 1500 kcal.
- Si el usuario no registra ejercicio, las calorías quemadas son cero y no aumentan el
  saldo permitido.
- Si la búsqueda no encuentra coincidencias, el sistema informa el resultado vacío y
  permite modificar la búsqueda.
- Si la cantidad de alimento o el peso registrado no es válida, el sistema explica el
  error en español y no guarda valores parciales.
- Si el usuario registra un alimento o ejercicio en una fecha distinta a hoy, el balance
  se actualiza para la fecha seleccionada, no para el día actual.
- Si existe más de un registro en la misma fecha, todos se incluyen una sola vez en los
  totales y en el historial.
- Si se corrige o elimina el pesaje más reciente, el peso actual pasa al pesaje más reciente
  restante y las metas dependientes se recalculan.
- Si una sesión de fuerza no tiene una estimación de calorías, se conserva como actividad
  registrada, pero no se inventa un valor quemado para el saldo.
- Si la meta de proteína y grasa deja cero o menos calorías para carbohidratos, la meta de
  carbohidratos es cero y el sistema informa que los macros pueden superar la meta calórica.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: El sistema MUST permitir registrar una cuenta e iniciar y cerrar sesión de
  forma segura.
- **FR-002**: El sistema MUST limitar cada perfil, comida, ejercicio, pesaje y conversación
  al usuario autenticado; las acciones de una cuenta MUST NOT permitir leer o modificar
  datos de otra cuenta.
- **FR-003**: El sistema MUST permitir completar y editar el perfil con nombre completo,
  sexo, edad, talla en centímetros, peso actual y meta en kilogramos, profesión, nivel de
  actividad laboral, días de gimnasio por semana, alergias o restricciones y notas de
  rutina. Los niveles laborales disponibles MUST ser sedentario, ligero, moderado e intenso.
- **FR-004**: Al guardar un perfil completo, el sistema MUST recalcular TMB con Mifflin-St
  Jeor: (10 × peso en kg) + (6.25 × talla en cm) - (5 × edad) + 5 para hombre y la misma
  suma con -161 para mujer. MUST calcular el GET base como TMB por el factor correspondiente
  al nivel laboral: 1.2 para sedentario, 1.375 para ligero, 1.55 para moderado y 1.725 para
  intenso. MUST recalcular las metas calóricas y de macros al guardar cambios relevantes del
  perfil.
- **FR-005**: La meta calórica diaria MUST ser el mayor valor entre GET menos 1100 kcal y
  1500 kcal; el déficit representa una estimación orientativa, no una garantía de pérdida de
  peso. MUST calcular la proteína como 2.0 g por kg de peso actual, las grasas como 25% de
  la meta calórica y los carbohidratos con las calorías restantes usando 4 kcal por gramo
  para proteínas y carbohidratos, y 9 kcal por gramo para grasas. Si no quedan calorías para
  carbohidratos, su meta MUST ser cero y el sistema MUST informar que los macros pueden
  superar la meta calórica. El ejercicio registrado MUST sumarse dinámicamente al saldo
  diario y no modificar el GET base.
- **FR-006**: El catálogo inicial MUST incluir 40 alimentos peruanos comunes con información
  de la TPCA del INS por cada 100 g de peso neto comestible, incluidas calorías y macros.
  El usuario MUST poder buscar alimentos por nombre.
- **FR-007**: El usuario MUST poder registrar alimentos en Desayuno, Almuerzo, Cena o Snack,
  especificando gramos. El sistema MUST calcular automáticamente calorías, proteínas,
  carbohidratos y grasas según los valores por 100 g.
- **FR-008**: El usuario MUST poder registrar sesiones de fuerza con ejercicios, series,
  repeticiones y peso, y sesiones de cardio con duración y calorías estimadas. Cuando se
  registre una estimación calórica para una sesión, el sistema MUST incluirla en el balance
  de la fecha correspondiente; MUST NOT inventar calorías para una sesión sin estimación.
- **FR-009**: El usuario MUST poder registrar, corregir y eliminar pesajes históricos con
  fecha y peso, y consultar un gráfico cronológico de progreso con referencia a su peso meta.
  El pesaje más reciente por fecha MUST determinar el peso actual del perfil; al corregir o
  eliminarlo, el peso actual MUST actualizarse al pesaje más reciente restante y las metas
  dependientes MUST recalcularse.
- **FR-010**: El dashboard MUST mostrar en forma compacta y adecuada a pantallas móviles la
  meta calórica, el consumo registrado, las calorías de gimnasio, el saldo restante y el
  avance de proteínas, carbohidratos y grasas.
- **FR-011**: Para cada fecha, el saldo restante MUST corresponder a la meta diaria más las
  calorías estimadas de ejercicio, menos las calorías consumidas en comidas registradas.
- **FR-012**: El usuario MUST poder enviar mensajes a un asistente IA que recomiende comidas
  peruanas y rutinas considerando profesión, rutina, alergias o restricciones y calorías
  restantes. Cada consulta MUST contar con el perfil completo del usuario y su resumen
  calórico del día. El asistente MUST evitar recomendaciones contrarias a alergias registradas
  y MUST aclarar que su orientación no sustituye atención médica.
- **FR-013**: La interfaz y los mensajes de error MUST estar en español usado en Perú.
- **FR-014**: Si una operación falla o el asistente no está disponible, el sistema MUST
  informar el problema en español y preservar los registros ya guardados.

### Key Entities *(include if feature involves data)*

- **Cuenta**: identidad de acceso que posee datos privados y un espacio personal.
- **Perfil**: datos personales, actividad, alergias, rutina, pesos y metas calculadas de una
  cuenta.
- **Alimento de referencia**: alimento peruano y sus valores nutricionales por 100 g de
  peso neto comestible, con referencia a TPCA.
- **Registro de comida**: alimentos, cantidades, tipo de comida y fecha, asociados a una
  cuenta.
- **Sesión de ejercicio**: actividades de fuerza o cardio, sus datos de entrenamiento,
  fecha y estimación calórica cuando esté disponible.
- **Pesaje**: peso medido en una fecha y asociado a una cuenta.
- **Resumen diario**: metas, comidas, ejercicio, macros y saldo calculados para una fecha.
- **Conversación de asistencia**: consultas y respuestas contextualizadas con el perfil y
  resumen diario de la cuenta.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Al menos el 90% de usuarios de prueba completa el registro y onboarding con
  perfil en menos de 5 minutos, sin asistencia.
- **SC-002**: En todos los casos de prueba de cálculo, TMB, GET, meta calórica y proteína
  coinciden con las reglas especificadas y el piso de ingesta nunca baja de 1500 kcal.
- **SC-003**: Al menos el 95% de las búsquedas de alimentos devuelve resultados o un estado
  vacío comprensible en menos de 2 segundos bajo condiciones normales de uso.
- **SC-004**: El dashboard refleja un cambio de comida o ejercicio en menos de 2 segundos
  después de guardarlo.
- **SC-005**: El 100% de las pruebas de acceso entre dos cuentas confirma que una cuenta no
  puede leer ni modificar los registros de la otra.
- **SC-006**: Al menos el 90% de usuarios de prueba completa sin ayuda el registro de una
  comida, una sesión de ejercicio y un pesaje.
- **SC-007**: En todas las conversaciones de prueba con perfil completo, las recomendaciones
  consideran las alergias registradas y el resumen calórico del día.

## Assumptions

- La experiencia inicial está dirigida a usuarios adultos que gestionan sus propios
  registros; no ofrece seguimiento clínico ni perfiles administrados para terceros.
- Para seleccionar la ecuación de Mifflin-St Jeor, el campo sexo ofrece las categorías
  hombre y mujer correspondientes a sus coeficientes estándar.
- La meta de grasa se calcula como 25% de la meta calórica diaria; la meta de carbohidratos
  usa las calorías restantes después de proteína y grasa. Esta distribución se usa porque
  no se especificó una proporción distinta.
- El pesaje más reciente por fecha mantiene actualizado el peso actual del perfil; las
  mediciones históricas anteriores no reemplazan el valor actual.
- Si una sesión de fuerza no incluye calorías estimadas, se registra el entrenamiento sin
  atribuirle gasto calórico; cardio sí requiere duración y estimación calórica.
- Los 40 alimentos iniciales se seleccionan entre alimentos peruanos comunes disponibles
  en TPCA, conservando valores y referencia de la fuente por 100 g comestibles.
- La selección del servicio y las tecnologías de implementación se rige por la constitución
  vigente y queda fuera de esta especificación de necesidades.
- Las recomendaciones del asistente son orientativas; los usuarios pueden editar sus
  registros y metas al actualizar su perfil.
