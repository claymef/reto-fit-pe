import json
import logging
import re
import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from nutrition.models import (
    DishIngredient,
    DishRecipe,
    FoodReference,
    Meal,
    MealItem,
    normalize_food_name,
)

logger = logging.getLogger(__name__)
CENT = Decimal("0.01")
ZERO = Decimal("0")
MILLI = Decimal("0.001")
BARCODE_MIN_LENGTH = 8
BARCODE_MAX_LENGTH = 14
OFF_PRODUCT_URL = "https://world.openfoodfacts.org/api/v2/product/"


def round_nutrient(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def item_totals(food, grams):
    multiplier = Decimal(grams) / Decimal("100")
    return {
        "kcal_total": round_nutrient((food.calories_kcal or ZERO) * multiplier),
        "protein_total_g": round_nutrient((food.protein_g or ZERO) * multiplier),
        "carbohydrate_total_g": round_nutrient((food.carbs_g or ZERO) * multiplier),
        "fat_total_g": round_nutrient((food.fat_g or ZERO) * multiplier),
        "fiber_total_g": round_nutrient((food.fiber_g or ZERO) * multiplier),
    }


def recipe_totals(recipe):
    totals = {
        "calories_kcal": ZERO,
        "protein_g": ZERO,
        "fat_g": ZERO,
        "carbs_g": ZERO,
        "fiber_g": ZERO,
    }
    for ingredient in recipe.ingredients.all():
        multiplier = ingredient.grams / Decimal("100")
        for field in totals:
            totals[field] += (getattr(ingredient.food, field) or ZERO) * multiplier
    return {field: round_nutrient(value) for field, value in totals.items()}


def serialize_recipe_totals(recipe):
    totals = recipe_totals(recipe)
    servings = recipe.servings
    return {
        "totals": totals,
        "per_serving": {
            field: round_nutrient(value / servings)
            for field, value in totals.items()
        },
    }


def sanitize_barcode(barcode):
    digits = re.sub(r"[^0-9]", "", str(barcode))
    if not BARCODE_MIN_LENGTH <= len(digits) <= BARCODE_MAX_LENGTH:
        raise ValidationError(
            {"barcode": "Ingresa un código de barras de 8 a 14 dígitos."}
        )
    return digits


def _off_decimal(nutriments, *keys):
    for key in keys:
        value = nutriments.get(key)
        if value is None:
            continue
        try:
            number = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            continue
        if number.is_finite() and number >= 0:
            return number
    return None


def _off_product_payload(barcode, product):
    nutriments = product.get("nutriments")
    if not isinstance(nutriments, dict):
        nutriments = {}
    energy = _off_decimal(nutriments, "energy-kcal_100g", "energy-kcal_value")
    if energy is None:
        energy_kj = _off_decimal(nutriments, "energy-kj_100g")
        energy = energy_kj / Decimal("4.184") if energy_kj is not None else None
    sodium_g = _off_decimal(nutriments, "sodium_100g")
    serving_quantity = _off_decimal({"serving": product.get("serving_quantity")}, "serving")
    serving_size = str(product.get("serving_size") or "").strip()
    if serving_quantity is not None and serving_quantity > 0:
        portion_grams = serving_quantity.quantize(MILLI, rounding=ROUND_HALF_UP)
        portion_label = serving_size or f"1 porción ({portion_grams:g} g/ml)"
    else:
        portion_grams = Decimal("100")
        portion_label = serving_size or "100 g/ml"

    name = (
        product.get("product_name_es")
        or product.get("product_name")
        or product.get("generic_name")
        or ""
    ).strip()
    if not name:
        return None
    return {
        "id": None,
        "code": None,
        "barcode": barcode,
        "name": name[:200],
        "brand": str(product.get("brands") or "")[:120],
        "source_type": FoodReference.SourceType.OPEN_FOOD_FACTS,
        "source_citation": "Open Food Facts",
        "group_code": "P",
        "group_name": "Productos empaquetados",
        "is_prepared_dish": False,
        "dish_category": None,
        "calories_kcal": energy,
        "protein_g": _off_decimal(nutriments, "proteins_100g"),
        "fat_g": _off_decimal(nutriments, "fat_100g"),
        "carbs_g": _off_decimal(nutriments, "carbohydrates_100g"),
        "sugars_g": _off_decimal(nutriments, "sugars_100g"),
        "fiber_g": _off_decimal(nutriments, "fiber_100g"),
        "iron_mg": None,
        "calcium_mg": None,
        "sodium_mg": sodium_g * Decimal("1000") if sodium_g is not None else None,
        "potassium_mg": None,
        "vitamin_c_mg": None,
        "vitamin_a_ug": None,
        "default_portion_grams": portion_grams,
        "default_portion_label": portion_label[:120],
    }


def lookup_open_food_facts(barcode):
    request = Request(
        f"{OFF_PRODUCT_URL}{barcode}.json",
        headers={"User-Agent": "RetoFitPE/1.0"},
    )
    try:
        with urlopen(request, timeout=8) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            return None
        logger.warning(
            "Open Food Facts lookup failed barcode=%s http_status=%s error=%s",
            barcode,
            exc.code,
            exc.reason,
        )
        return None
    except (URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.warning(
            "Open Food Facts lookup failed barcode=%s exception_type=%s error=%s",
            barcode,
            type(exc).__name__,
            exc,
        )
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("status") != 1 or not isinstance(payload.get("product"), dict):
        return None
    return _off_product_payload(barcode, payload["product"])


def lookup_food_by_barcode(owner, raw_barcode):
    barcode = sanitize_barcode(raw_barcode)
    local_food = (
        FoodReference.objects.filter(barcode=barcode)
        .filter(Q(created_by__isnull=True) | Q(created_by=owner))
        .order_by("created_by_id", "id")
        .first()
    )
    if local_food:
        return {"status": "found_local", "barcode": barcode, "food": local_food}
    external_food = lookup_open_food_facts(barcode)
    if external_food:
        return {"status": "found_external", "barcode": barcode, "food": external_food}
    return {"status": "not_found", "barcode": barcode}


PACKAGED_NUTRIENT_FIELDS = (
    "calories_kcal",
    "protein_g",
    "fat_g",
    "carbs_g",
    "sugars_g",
    "fiber_g",
    "sodium_mg",
)


def _normalized_packaged_values(data):
    barcode = sanitize_barcode(data["barcode"]) if data.get("barcode") else None
    mode = data["input_mode"]
    portion = data.get("default_portion_grams")
    label = (data.get("default_portion_label") or "").strip()
    nutrients = {
        field: data.get(field)
        for field in PACKAGED_NUTRIENT_FIELDS
    }
    if mode == "per_serving":
        serving_grams = data.get("serving_grams")
        if serving_grams is None or serving_grams <= 0:
            raise ValidationError({"serving_grams": "Indica una porción mayor a cero."})
        nutrients = {
            field: (
                (value * Decimal("100") / serving_grams).quantize(
                    MILLI, rounding=ROUND_HALF_UP
                )
                if value is not None
                else None
            )
            for field, value in nutrients.items()
        }
        portion = serving_grams
        label = label or f"1 porción ({serving_grams:g} g/ml)"
    else:
        portion = portion or Decimal("100")
        label = label or f"{portion:g} g/ml"
    if portion <= 0:
        raise ValidationError(
            {"default_portion_grams": "La porción debe ser mayor a cero."}
        )
    name = data["name"].strip()
    if not name:
        raise ValidationError({"name": "El nombre del producto es obligatorio."})
    return {
        "barcode": barcode,
        "name": name,
        "brand": data.get("brand", "").strip(),
        **nutrients,
        "default_portion_grams": portion,
        "default_portion_label": label[:120],
        "source_type": data.get(
            "source_type", FoodReference.SourceType.USER_CUSTOM
        ),
    }


def _check_owner_barcode(owner, barcode, *, exclude_id=None):
    if not barcode:
        return
    foods = FoodReference.objects.filter(created_by=owner, barcode=barcode)
    if exclude_id:
        foods = foods.exclude(pk=exclude_id)
    if foods.exists():
        raise ValidationError(
            {"barcode": "Ya tienes un producto guardado con ese código de barras."}
        )


def _assign_packaged_fields(food, values):
    food.name = values["name"]
    food.search_name = normalize_food_name(values["name"])
    food.barcode = values["barcode"]
    food.brand = values["brand"]
    food.group_code = "P"
    food.group_name = "Productos empaquetados"
    food.is_prepared_dish = False
    food.dish_category = None
    food.source_type = values["source_type"]
    food.source_citation = (
        "Open Food Facts"
        if values["source_type"] == FoodReference.SourceType.OPEN_FOOD_FACTS
        else "Producto ingresado por usuario"
    )
    for field in PACKAGED_NUTRIENT_FIELDS:
        value = values[field]
        setattr(
            food,
            field,
            value.quantize(MILLI, rounding=ROUND_HALF_UP) if value is not None else None,
        )
    food.default_portion_grams = values["default_portion_grams"].quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    food.default_portion_label = values["default_portion_label"]
    return food


@transaction.atomic
def create_custom_food(owner, data):
    values = _normalized_packaged_values(data)
    _check_owner_barcode(owner, values["barcode"])
    food = FoodReference(
        code=f"CUSTOM-{uuid.uuid4().hex}",
        created_by=owner,
    )
    _assign_packaged_fields(food, values)
    food.save()
    return food


@transaction.atomic
def update_custom_food(food, owner, data):
    values = _normalized_packaged_values(data)
    _check_owner_barcode(owner, values["barcode"], exclude_id=food.pk)
    _assign_packaged_fields(food, values)
    food.save()
    return food


def replace_meal_items(meal, item_data):
    if not item_data:
        raise ValidationError({"items": "Agrega al menos un alimento a la comida."})

    food_ids = {item["food_id"] for item in item_data}
    foods = (
        FoodReference.objects.filter(
            Q(created_by__isnull=True) | Q(created_by=meal.owner),
            id__in=food_ids,
        )
        .in_bulk()
    )
    if len(foods) != len(food_ids):
        raise ValidationError({"items": "Uno o más alimentos no existen."})

    MealItem.objects.filter(meal=meal).delete()
    MealItem.objects.bulk_create(
        [
            MealItem(
                meal=meal,
                food=foods[item["food_id"]],
                grams=item["grams"],
                **item_totals(foods[item["food_id"]], item["grams"]),
            )
            for item in item_data
        ]
    )


@transaction.atomic
def create_meal(owner, date, category, item_data):
    meal = Meal.objects.create(owner=owner, date=date, category=category)
    replace_meal_items(meal, item_data)
    return meal


@transaction.atomic
def update_meal(meal, changes):
    item_data = changes.pop("items", None)
    for field, value in changes.items():
        setattr(meal, field, value)
    meal.save()
    if item_data is not None:
        replace_meal_items(meal, item_data)
    return meal


def replace_recipe_ingredients(recipe, ingredient_data):
    if not ingredient_data:
        raise ValidationError({"ingredients": "Agrega al menos un ingrediente."})

    food_ids = {item["food_id"] for item in ingredient_data}
    foods = (
        FoodReference.objects.filter(
            Q(created_by__isnull=True) | Q(created_by=recipe.user),
            id__in=food_ids,
        )
        .in_bulk()
    )
    if len(foods) != len(food_ids):
        raise ValidationError({"ingredients": "Uno o más alimentos no existen."})
    if any(food.is_prepared_dish for food in foods.values()):
        raise ValidationError(
            {"ingredients": "Las recetas solo pueden usar alimentos individuales."}
        )

    DishIngredient.objects.filter(recipe=recipe).delete()
    DishIngredient.objects.bulk_create(
        [
            DishIngredient(
                recipe=recipe,
                food=foods[item["food_id"]],
                grams=item["grams"],
            )
            for item in ingredient_data
        ]
    )


@transaction.atomic
def create_recipe(owner, recipe_data):
    ingredient_data = recipe_data.pop("ingredients")
    recipe = DishRecipe.objects.create(user=owner, **recipe_data)
    replace_recipe_ingredients(recipe, ingredient_data)
    return recipe


@transaction.atomic
def update_recipe(recipe, changes):
    ingredient_data = changes.pop("ingredients", None)
    for field, value in changes.items():
        setattr(recipe, field, value)
    recipe.save()
    if ingredient_data is not None:
        replace_recipe_ingredients(recipe, ingredient_data)
    return recipe


@transaction.atomic
def create_meal_from_recipe(owner, recipe, servings_consumed, date, category, eaten_at=None):
    multiplier = Decimal(servings_consumed) / recipe.servings
    items = [
        {
            "food_id": ingredient.food_id,
            "grams": ingredient.grams * multiplier,
        }
        for ingredient in recipe.ingredients.all()
    ]
    meal = Meal.objects.create(
        owner=owner,
        recipe=recipe,
        date=date,
        category=category,
        eaten_at=eaten_at,
    )
    replace_meal_items(meal, items)
    return meal
