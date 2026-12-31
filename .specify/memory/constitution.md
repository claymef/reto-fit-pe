<!--
Sync Impact Report
Version change: sin versión previa -> 1.0.0 (constitución inicial).
Principios modificados:
- Principio previo sin nombre (1) -> I. Stack tecnológico cerrado
- Principio previo sin nombre (2) -> II. Español (Perú) en la experiencia
- Principio previo sin nombre (3) -> III. Aislamiento de datos y autenticación
- Principio previo sin nombre (4) -> IV. Cálculos nutricionales basados en TPCA
- Principio previo sin nombre (5) -> V. Metas seguras y asistencia contextual
Secciones añadidas al definir sus espacios de plantilla:
- Restricciones técnicas, seguridad y nutrición
- Flujo de desarrollo y control de calidad
Secciones eliminadas: ninguna.
TODO diferido: confirmar la fecha original de ratificación.
-->

# RetoFit PE Constitution

## Core Principles

### I. Stack tecnológico cerrado
El backend MUST usar Python 3.12 o superior, Django 5, Django Ninja y PostgreSQL.
El frontend MUST usar React con Vite, Tailwind CSS, Axios, Lucide React y Recharts.
Estas tecnologías son el stack aprobado; cualquier sustitución requiere una enmienda
de esta constitución para evitar incompatibilidades y decisiones divergentes.

### II. Español (Perú) en la experiencia
Todo texto visible de la interfaz, los mensajes de error y los comentarios en el
código MUST estar en español usado en Perú. Los términos técnicos inevitables
pueden conservar su forma estándar cuando traducirlos reduzca claridad.
La regla mantiene una experiencia coherente y comprensible para sus usuarios.

### III. Aislamiento de datos y autenticación
La autenticación MUST usar JWT mediante django-ninja-jwt. Cada consulta, operación
de lectura y escritura y recurso expuesto MUST quedar limitado al usuario autenticado;
ningún usuario puede acceder a los datos del otro, incluso si conoce o altera un
identificador. Las pruebas MUST verificar este límite entre cuentas.
El aislamiento es un requisito de privacidad para el uso multiusuario del proyecto.

### IV. Cálculos nutricionales basados en TPCA
Los alimentos de referencia MUST derivarse de las Tablas Peruanas de Composición de
Alimentos (TPCA) por cada 100 g de peso neto comestible. La Tasa Metabólica Basal
(TMB) MUST calcularse con Mifflin-St Jeor. El Gasto Energético Total (GET) base MUST
ser la TMB multiplicada por el factor de actividad laboral/profesión correspondiente:
sedentario 1.2, ligero 1.375, moderado 1.55 e intenso 1.725. Las calorías de ejercicios
de gimnasio registrados MUST sumarse dinámicamente al saldo diario, sin confundirse
con el GET base. Las unidades, factores y origen de datos MUST conservarse verificables.
Estos criterios hacen los resultados reproducibles y pertinentes a la referencia peruana.

### V. Metas seguras y asistencia contextual
La meta de déficit predeterminada MUST ser de 1100 kcal por día, presentada como una
estimación orientativa de pérdida aproximada de 1 kg por semana, no como garantía.
La ingesta calórica resultante MUST respetar un piso de 1500 kcal por día; si el déficit
objetivo lo vulnera, prevalece el piso seguro. La meta de proteína MUST ser de 2.0 g por
kg de peso corporal. El asistente IA, usando google-genai, MUST recibir en cada solicitud
el perfil completo del usuario (profesión, rutina, alergias, peso actual y peso meta) y
su resumen calórico del día. El sistema MUST mantener esos datos limitados al usuario
autenticado y no presentar la salida de IA como diagnóstico médico.
Los límites protegen contra recomendaciones descontextualizadas o que ignoren seguridad.

## Restricciones técnicas, seguridad y nutrición

Las versiones y librerías indicadas en el Principio I son obligatorias. Los datos
personales, alergias y registros de salud MUST manejarse con acceso autenticado y
aislamiento por usuario desde la capa de API hasta el almacenamiento. Los cálculos
nutricionales MUST aplicar las fórmulas, factores, unidades y límites de los Principios
IV y V de forma consistente en todas las pantallas y servicios.

## Flujo de desarrollo y control de calidad

Cada cambio MUST incluir pruebas proporcionales al comportamiento afectado. Las pruebas
de cálculos MUST cubrir las fórmulas y límites nutricionales; las pruebas de API MUST
comprobar la autorización y el aislamiento entre usuarios; y las pruebas de integración
del asistente MUST confirmar que recibe el perfil completo y el resumen calórico.
Antes de integrar un cambio, la revisión MUST verificar su conformidad con esta
constitución y los controles de calidad del proyecto. Las desviaciones requieren una
enmienda aprobada o una excepción documentada y acotada.

## Governance

Esta constitución prevalece sobre prácticas y decisiones técnicas incompatibles. Para
enmendarla, la propuesta MUST identificar los principios o secciones afectados, justificar
el cambio, describir sus efectos y actualizar este documento junto con la guía y pruebas
directamente dependientes. Los cambios requieren revisión y aprobación de quienes
mantienen el proyecto antes de integrarse.

El versionado MUST seguir SemVer: MAJOR para eliminar o redefinir de manera incompatible
un principio; MINOR para agregar un principio o ampliar materialmente el alcance
normativo; PATCH para aclaraciones y correcciones sin cambio de obligaciones. Cada
revisión de código MUST comprobar el cumplimiento de los principios aplicables y aportar
pruebas para los requisitos verificables afectados. Las excepciones MUST indicar motivo,
alcance y duración, y no pueden debilitar el aislamiento de datos ni el piso calórico.

**Version**: 1.0.0 | **Ratified**: TODO(RATIFICATION_DATE): confirmar la fecha original de ratificación | **Last Amended**: 2026-12-29
