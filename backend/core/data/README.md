# Datos TPCA autorizados

`seed_tpca` carga un archivo JSON suministrado por quien mantiene el proyecto; no
incluye una copia de filas de las TPCA. El repositorio del INS identifica la obra
vigente como la 11.ª edición digital 2023 y declara licencia
CC BY-NC-ND 3.0 US. Antes de incorporar un conjunto de datos derivado, confirma que
su uso y redistribución estén autorizados por la licencia o por el titular.

El archivo de entrada debe ser una lista de exactamente 40 objetos, cada uno con:

- `source_code`, `name`, `category`
- `kcal_100g`, `protein_100g`, `carbohydrate_100g`, `fat_100g`
- `source_edition`, `source_reference`

Los cuatro nutrientes deben expresar los valores TPCA por 100 g comestibles, como
números no negativos con hasta dos decimales. Cada código debe identificar una sola
fila; las referencias deben permitir ubicar el dato en la fuente consultada.

Fuente oficial: [Tablas peruanas de composición de alimentos, 11.ª edición digital
2023, Instituto Nacional de Salud](https://hdl.handle.net/20.500.14196/1773).

## Archivo local de estimaciones generales

`alimentos_pe.json` es un catálogo local de estimaciones aproximadas por 100 g;
no contiene datos TPCA ni sustituye valores analíticos o específicos de marcas y
recetas. Se mantiene fuera de Git. Para cargarlo expresamente en desarrollo:

```powershell
python manage.py seed_tpca --file "core\data\alimentos_pe.json"
```

Los valores de platos preparados, cortes y productos comerciales pueden variar
considerablemente. Revisa las etiquetas y recetas reales antes de usar los datos
para tomar decisiones nutricionales.
