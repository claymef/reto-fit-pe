import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from nutrition.models import DishIngredient, DishRecipe, FoodReference

CATALOG_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "tablas_peruanas_composicion_alimentos.json"
)
CITATION = "TPCA INS/CENAN Perú, 10.ª ed. (2017)"
MAIN_NUTRIENTS = {
    "energia_kcal": "calories_kcal",
    "proteinas_g": "protein_g",
    "grasa_total_g": "fat_g",
    "carbohidratos_totales_g": "carbs_g",
}
OPTIONAL_NUTRIENTS = {
    "fibra_dietaria_g": "fiber_g",
    "hierro_mg": "iron_mg",
    "calcio_mg": "calcium_mg",
    "sodio_mg": "sodium_mg",
    "potasio_mg": "potassium_mg",
    "vitamina_c_mg": "vitamin_c_mg",
    "vitamina_a_ug": "vitamin_a_ug",
}
EXAMPLE_RECIPES = (
    (
        "Avena con leche y huevo",
        "Desayuno alto en proteína.",
        {"A7": "40", "G11": "200", "J3": "50"},
    ),
    (
        "Pollo con arroz y ensalada",
        "Pechuga con arroz, lechuga y tomate.",
        {"F82": "150", "A2": "150", "B53": "50", "B79": "50"},
    ),
    (
        "Lentejas con arroz y carne",
        "Plato de lentejas, arroz y res.",
        {"T53": "150", "A2": "100", "F35": "100"},
    ),
    (
        "Quinua con pollo y verduras",
        "Quinua cocida con pollo, zanahoria y cebolla.",
        {"A53": "150", "F82": "120", "B85": "60", "B26": "30"},
    ),
    (
        "Camote con huevo y palta",
        "Camote cocido acompañado de huevo y palta.",
        {"U3": "150", "J3": "100", "C55": "30"},
    ),
    (
        "Yogur con plátano y avena",
        "Colación de yogur, plátano y avena.",
        {"G20": "200", "C70": "100", "A7": "25"},
    ),
)


def _clean_name(name):
    return (
        name.replace("(uno)", "(Puno)")
        .replace("(unín)", "(Junín)")
        .replace("(\ufffduno)", "(Puno)")
        .replace("(\ufffdunín)", "(Junín)")
    )


def _nutrient_value(value, *, required):
    if isinstance(value, str) and value.strip().casefold() == "traza":
        return Decimal("0")
    if value is None:
        return Decimal("0") if required else None
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise CommandError(f"Valor de nutriente inválido: {value!r}.") from exc
    if not result.is_finite():
        raise CommandError(f"Valor de nutriente no finito: {value!r}.")
    return result


def _sanitize_nutrients(raw):
    return {
        field: _nutrient_value(
            value, required=field in MAIN_NUTRIENTS
        )
        for field, value in raw.items()
        if field != "agua_g"
    }


def _mapped_nutrients(raw):
    sanitized = _sanitize_nutrients(raw)
    return {
        **{
            target: sanitized.get(source)
            for source, target in MAIN_NUTRIENTS.items()
        },
        **{
            target: sanitized.get(source)
            for source, target in OPTIONAL_NUTRIENTS.items()
        },
    }


def _average_nutrients(rows):
    mapped = [_mapped_nutrients(row["nutrientes"]) for row in rows]
    averaged = {}
    for field in MAIN_NUTRIENTS.values():
        values = [row[field] for row in mapped if row[field] is not None]
        averaged[field] = sum(values, Decimal("0")) / len(values)
    for field in OPTIONAL_NUTRIENTS.values():
        values = [row[field] for row in mapped if row[field] is not None]
        averaged[field] = (
            sum(values, Decimal("0")) / len(values) if values else None
        )
    return averaged


def _food_values(row, *, is_prepared_dish, nutrients):
    group_code = row["grupo_codigo"]
    category = row.get("categoria") if is_prepared_dish else None
    if is_prepared_dish:
        portion_grams = Decimal("250") if category == "ENTRADAS" else Decimal("350")
        portion_label = (
            "1 plato entrada (250 g)"
            if category == "ENTRADAS"
            else "1 plato segundo (350 g)"
        )
    else:
        portion_grams = Decimal("100")
        portion_label = "100 g"
    return {
        "name": _clean_name(row["nombre"]),
        "group_code": group_code,
        "group_name": row["grupo"],
        "is_prepared_dish": is_prepared_dish,
        "dish_category": category,
        **nutrients,
        "default_portion_grams": portion_grams,
        "default_portion_label": portion_label,
        "source_citation": CITATION,
    }


def _load_catalog(source):
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CommandError(f"No se pudo leer el catálogo TPCA: {exc}") from exc
    if not isinstance(data, dict):
        raise CommandError("El catálogo TPCA debe ser un objeto JSON.")
    foods = data.get("alimentos")
    preparations = data.get("preparaciones")
    groups = data.get("metadata", {}).get("grupos")
    if (
        not isinstance(foods, list)
        or len(foods) != 928
        or not isinstance(preparations, list)
        or len(preparations) != 942
        or not isinstance(groups, dict)
    ):
        raise CommandError(
            "El catálogo debe incluir 928 alimentos, 942 preparaciones y sus grupos."
        )
    return foods, preparations


@transaction.atomic
def _upsert_catalog(foods, preparations, groups):
    count = 0
    for row in foods:
        if row["grupo_codigo"] not in groups:
            raise CommandError(f"Grupo no reconocido para el código {row['codigo']}.")
        values = _food_values(
            row,
            is_prepared_dish=False,
            nutrients=_mapped_nutrients(row["nutrientes"]),
        )
        values["group_name"] = groups[row["grupo_codigo"]]
        FoodReference.objects.update_or_create(code=row["codigo"], defaults=values)
        count += 1

    grouped = defaultdict(list)
    for row in preparations:
        grouped[row["codigo"]].append(row)
    for code, rows in grouped.items():
        first = rows[0]
        category = first.get("categoria")
        if category not in {"ENTRADAS", "SEGUNDOS"} or any(
            row.get("categoria") != category for row in rows
        ):
            raise CommandError(f"Categoría inconsistente en la preparación {code}.")
        if first["grupo_codigo"] not in groups:
            raise CommandError(f"Grupo no reconocido para el código {code}.")
        values = _food_values(
            first,
            is_prepared_dish=True,
            nutrients=_average_nutrients(rows),
        )
        values["group_name"] = groups[first["grupo_codigo"]]
        FoodReference.objects.update_or_create(code=code, defaults=values)
        count += 1

    foods_by_code = FoodReference.objects.in_bulk(
        [code for _, _, ingredients in EXAMPLE_RECIPES for code in ingredients],
        field_name="code",
    )
    for name, notes, ingredients in EXAMPLE_RECIPES:
        missing_codes = set(ingredients) - foods_by_code.keys()
        if missing_codes:
            raise CommandError(
                f"Faltan códigos de alimentos para la receta {name}: "
                f"{', '.join(sorted(missing_codes))}."
            )
        recipe, _ = DishRecipe.objects.update_or_create(
            user=None,
            name=name,
            defaults={"servings": Decimal("1"), "notes": notes},
        )
        recipe.ingredients.all().delete()
        DishIngredient.objects.bulk_create(
            [
                DishIngredient(
                    recipe=recipe,
                    food=foods_by_code[code],
                    grams=Decimal(grams),
                )
                for code, grams in ingredients.items()
            ]
        )
    return count, len(grouped)


class Command(BaseCommand):
    help = "Carga o actualiza el catálogo TPCA INS/CENAN y recetas base."

    def handle(self, *args, **options):
        foods, preparations = _load_catalog(CATALOG_PATH)
        groups = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))["metadata"]["grupos"]
        loaded, unique_dishes = _upsert_catalog(foods, preparations, groups)
        self.stdout.write(
            self.style.SUCCESS(
                f"Catálogo TPCA actualizado: {len(foods)} alimentos, "
                f"{len(preparations)} filas de preparaciones agrupadas en "
                f"{unique_dishes} platos; {loaded} códigos y "
                f"{len(EXAMPLE_RECIPES)} recetas base."
            )
        )
