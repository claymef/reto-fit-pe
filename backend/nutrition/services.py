from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction

from nutrition.models import FoodReference, Meal, MealItem

CENT = Decimal("0.01")


def round_nutrient(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def item_totals(food, grams):
    multiplier = Decimal(grams) / Decimal("100")
    return {
        "kcal_total": round_nutrient(food.kcal_100g * multiplier),
        "protein_total_g": round_nutrient(food.protein_100g * multiplier),
        "carbohydrate_total_g": round_nutrient(food.carbohydrate_100g * multiplier),
        "fat_total_g": round_nutrient(food.fat_100g * multiplier),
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
