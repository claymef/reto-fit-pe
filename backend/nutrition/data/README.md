# Catálogo TPCA

El comando `python manage.py seed_tpca` carga el catálogo local
`nutrition/data/tablas_peruanas_composicion_alimentos.json`. Importa los alimentos
individuales y agrupa las preparaciones por código, promediando los estratos
disponibles. La importación es idempotente y no elimina otros registros.

El catálogo contiene datos atribuidos a las *Tablas Peruanas de Composición de
Alimentos*, INS/CENAN, 10.ª edición (2017). Verifica los términos de uso y
redistribución aplicables antes de publicar o redistribuir el archivo fuente o
datos derivados.

Fuente institucional actual: [Tablas peruanas de composición de alimentos,
11.ª edición digital 2023, Instituto Nacional de Salud](https://hdl.handle.net/20.500.14196/1773).

Los nutrientes de platos preparados y recetas son estimaciones de referencia y
pueden variar según los ingredientes y la preparación real. Revisa las porciones y
etiquetas aplicables antes de usar estos valores.
