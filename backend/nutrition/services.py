from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction

from nutrition.models import DishIngredient, DishRecipe, FoodReference, Meal, MealItem

CENT = Decimal("0.01")
ZERO = Decimal("0")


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


def replace_meal_items(meal, item_data):
    if not item_data:
        raise ValidationError({"items": "Agrega al menos un alimento a la comida."})

    food_ids = {item["food_id"] for item in item_data}
    foods = FoodReference.objects.in_bulk(food_ids)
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
    foods = FoodReference.objects.in_bulk(food_ids)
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
        owner=owner, date=date, category=category, eaten_at=eaten_at
    )
    replace_meal_items(meal, items)
    return meal
