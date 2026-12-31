import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from time import perf_counter

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import DecimalField
from django.utils import timezone

from nutrition.models import (
    DishIngredient,
    DishRecipe,
    FoodReference,
    normalize_food_name,
)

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
    return foods, preparations, groups


def _food_record(row, *, prepared, groups, nutrients=None):
    if row["grupo_codigo"] not in groups:
        raise CommandError(f"Grupo no reconocido para el código {row['codigo']}.")
    values = _food_values(
        row,
        is_prepared_dish=prepared,
        nutrients=nutrients if nutrients is not None else _mapped_nutrients(row["nutrientes"]),
    )
    values["group_name"] = groups[row["grupo_codigo"]]
    food = FoodReference(
        code=row["codigo"],
        search_name=normalize_food_name(values["name"]),
        **values,
    )
    for field in FoodReference._meta.concrete_fields:
        if isinstance(field, DecimalField):
            value = getattr(food, field.name)
            if value is not None:
                quantum = Decimal(1).scaleb(-field.decimal_places)
                setattr(
                    food,
                    field.name,
                    value.quantize(quantum, rounding=ROUND_HALF_UP),
                )
    return food


FOOD_UPDATE_FIELDS = [
    "name",
    "search_name",
    "group_code",
    "group_name",
    "is_prepared_dish",
    "dish_category",
    "calories_kcal",
    "protein_g",
    "fat_g",
    "carbs_g",
    "fiber_g",
    "iron_mg",
    "calcium_mg",
    "sodium_mg",
    "potassium_mg",
    "vitamin_c_mg",
    "vitamin_a_ug",
    "default_portion_grams",
    "default_portion_label",
    "source_citation",
]


def _store_foods(rows, *, prepared, groups, existing_by_code, batch_size=250):
    new_foods = []
    changed_foods = []
    for row, nutrients in rows:
        candidate = _food_record(
            row,
            prepared=prepared,
            groups=groups,
            nutrients=nutrients,
        )
        current = existing_by_code.get(candidate.code)
        if current is None:
            new_foods.append(candidate)
            continue
        changed = False
        for field in FOOD_UPDATE_FIELDS:
            value = getattr(candidate, field)
            if getattr(current, field) != value:
                setattr(current, field, value)
                changed = True
        if changed:
            changed_foods.append(current)

    if new_foods:
        created = FoodReference.objects.bulk_create(
            new_foods, batch_size=batch_size
        )
        for food in created:
            existing_by_code[food.code] = food
    if changed_foods:
        FoodReference.objects.bulk_update(
            changed_foods,
            fields=FOOD_UPDATE_FIELDS,
            batch_size=batch_size,
        )
        for food in changed_foods:
            existing_by_code[food.code] = food
    return len(new_foods), len(changed_foods)


def _ingredient_food_rows(foods, groups):
    ingredient_rows = []
    for row in foods:
        if row["grupo_codigo"] not in groups:
            raise CommandError(f"Grupo no reconocido para el código {row['codigo']}.")
        ingredient_rows.append((row, _mapped_nutrients(row["nutrientes"])))
    return ingredient_rows


def _prepared_food_rows(preparations, groups):
    grouped = defaultdict(list)
    for row in preparations:
        grouped[row["codigo"]].append(row)
    prepared_rows = []
    for code, rows in grouped.items():
        first = rows[0]
        category = first.get("categoria")
        if category not in {"ENTRADAS", "SEGUNDOS"} or any(
            row.get("categoria") != category for row in rows
        ):
            raise CommandError(f"Categoría inconsistente en la preparación {code}.")
        if first["grupo_codigo"] not in groups:
            raise CommandError(f"Grupo no reconocido para el código {code}.")
        prepared_rows.append((first, _average_nutrients(rows)))
    return prepared_rows


def _upsert_base_recipes(existing_by_code, batch_size=250):
    recipe_names = [name for name, _, _ in EXAMPLE_RECIPES]
    stored_recipes = list(
        DishRecipe.objects.filter(user__isnull=True, name__in=recipe_names).order_by("id")
    )
    recipes_by_name = {}
    duplicate_recipe_ids = []
    for recipe in stored_recipes:
        if recipe.name in recipes_by_name:
            duplicate_recipe_ids.append(recipe.pk)
        else:
            recipes_by_name[recipe.name] = recipe
    if duplicate_recipe_ids:
        DishRecipe.objects.filter(pk__in=duplicate_recipe_ids).delete()

    new_recipes = []
    changed_recipes = []
    for name, notes, _ in EXAMPLE_RECIPES:
        recipe = recipes_by_name.get(name)
        if recipe is None:
            recipe = DishRecipe(
                user=None,
                name=name,
                servings=Decimal("1"),
                notes=notes,
            )
            new_recipes.append(recipe)
            recipes_by_name[name] = recipe
            continue
        if recipe.servings != Decimal("1") or recipe.notes != notes:
            recipe.servings = Decimal("1")
            recipe.notes = notes
            recipe.updated_at = timezone.now()
            changed_recipes.append(recipe)

    if new_recipes:
        DishRecipe.objects.bulk_create(new_recipes, batch_size=batch_size)
    if changed_recipes:
        DishRecipe.objects.bulk_update(
            changed_recipes,
            fields=["servings", "notes", "updated_at"],
            batch_size=batch_size,
        )

    missing_codes = {
        code
        for _, _, ingredients in EXAMPLE_RECIPES
        for code in ingredients
        if code not in existing_by_code
    }
    if missing_codes:
        raise CommandError(
            "Faltan códigos de alimentos para las recetas base: "
            f"{', '.join(sorted(missing_codes))}."
        )

    recipe_ids = [
        recipe.pk for recipe in recipes_by_name.values() if recipe.pk is not None
    ]
    existing_ingredients = list(
        DishIngredient.objects.filter(recipe_id__in=recipe_ids)
        .select_related("recipe", "food")
        .order_by("id")
    )
    ingredients_by_recipe = defaultdict(dict)
    stale_ids = []
    for ingredient in existing_ingredients:
        recipe_ingredients = ingredients_by_recipe[ingredient.recipe.name]
        code = ingredient.food.code
        if code in recipe_ingredients:
            stale_ids.append(ingredient.pk)
        else:
            recipe_ingredients[code] = ingredient

    new_ingredients = []
    changed_ingredients = []
    keep_ids = set()
    for name, _, ingredients in EXAMPLE_RECIPES:
        recipe = recipes_by_name[name]
        current_ingredients = ingredients_by_recipe[name]
        for code, grams in ingredients.items():
            food = existing_by_code[code]
            amount = Decimal(grams)
            current = current_ingredients.get(code)
            if current is None:
                new_ingredients.append(
                    DishIngredient(recipe=recipe, food=food, grams=amount)
                )
                continue
            keep_ids.add(current.pk)
            if current.food_id != food.pk or current.grams != amount:
                current.food = food
                current.grams = amount
                changed_ingredients.append(current)
    stale_ids.extend(
        ingredient.pk
        for recipe_name, current_ingredients in ingredients_by_recipe.items()
        for code, ingredient in current_ingredients.items()
        if ingredient.pk not in keep_ids
    )
    if stale_ids:
        DishIngredient.objects.filter(pk__in=set(stale_ids)).delete()
    if new_ingredients:
        DishIngredient.objects.bulk_create(
            new_ingredients, batch_size=batch_size
        )
    if changed_ingredients:
        DishIngredient.objects.bulk_update(
            changed_ingredients,
            fields=["food", "grams"],
            batch_size=batch_size,
        )
    return len(recipes_by_name)


@transaction.atomic
def _upsert_catalog(foods, preparations, groups, progress):
    existing_by_code = FoodReference.objects.in_bulk(field_name="code")
    ingredient_rows = _ingredient_food_rows(foods, groups)
    food_new, food_changed = _store_foods(
        ingredient_rows,
        prepared=False,
        groups=groups,
        existing_by_code=existing_by_code,
    )
    progress(
        f"Alimentos: {len(foods)} procesados "
        f"({food_new} nuevos, {food_changed} actualizados)."
    )

    prepared_rows = _prepared_food_rows(preparations, groups)
    dish_new, dish_changed = _store_foods(
        prepared_rows,
        prepared=True,
        groups=groups,
        existing_by_code=existing_by_code,
    )
    progress(
        f"Preparaciones consolidadas: {len(prepared_rows)} platos "
        f"({dish_new} nuevos, {dish_changed} actualizados)."
    )

    recipe_count = _upsert_base_recipes(existing_by_code)
    progress(f"Recetas base: {recipe_count} sincronizadas.")
    return len(prepared_rows)


class Command(BaseCommand):
    help = "Carga o actualiza el catálogo TPCA INS/CENAN y recetas base."

    def _progress(self, message):
        self.stdout.write(message, ending="\n")
        self.stdout.flush()

    def handle(self, *args, **options):
        started_at = perf_counter()
        data = _load_catalog(CATALOG_PATH)
        foods, preparations, groups = data
        self._progress("Catálogo TPCA: JSON leído.")

        unique_dishes = _upsert_catalog(
            foods,
            preparations,
            groups,
            progress=self._progress,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"TPCA completado en {perf_counter() - started_at:.2f} s "
                f"({len(foods)} alimentos, {unique_dishes} platos, "
                f"{len(EXAMPLE_RECIPES)} recetas base)."
            ),
            ending="\n",
        )
        self.stdout.flush()
