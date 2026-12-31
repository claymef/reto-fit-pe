from datetime import date as Date
from decimal import Decimal
from typing import Literal

from django.core.exceptions import ValidationError
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Field, Router, Schema

from nutrition.models import FoodReference, Meal, MealItem, normalize_food_name
from nutrition.services import create_meal, update_meal

router = Router()


class MealItemIn(Schema):
    food_id: int
    grams: Decimal = Field(..., gt=0, le=10000)


class MealCreateIn(Schema):
    date: Date
    category: Literal["Desayuno", "Almuerzo", "Cena", "Snack"]
    items: list[MealItemIn] = Field(..., min_length=1, max_length=50)


class MealPatchIn(Schema):
    date: Date | None = None
    category: Literal["Desayuno", "Almuerzo", "Cena", "Snack"] | None = None
    items: list[MealItemIn] | None = Field(None, min_length=1, max_length=50)


def _number(value):
    return float(value) if value is not None else None


def _food_payload(food):
    return {
        "id": food.id,
        "source_code": food.source_code,
        "name": food.name,
        "category": food.category,
        "kcal_100g": _number(food.kcal_100g),
        "protein_100g": _number(food.protein_100g),
        "carbohydrate_100g": _number(food.carbohydrate_100g),
        "fat_100g": _number(food.fat_100g),
        "source_edition": food.source_edition,
        "source_reference": food.source_reference,
    }


def _meal_item_payload(item):
    return {
        "id": item.id,
        "food": _food_payload(item.food),
        "grams": _number(item.grams),
        "kcal_total": _number(item.kcal_total),
        "protein_total_g": _number(item.protein_total_g),
        "carbohydrate_total_g": _number(item.carbohydrate_total_g),
        "fat_total_g": _number(item.fat_total_g),
    }


def _meal_payload(meal):
    return {
        "id": meal.id,
        "date": meal.date.isoformat(),
        "category": meal.category,
        "created_at": meal.created_at.isoformat(),
        "items": [_meal_item_payload(item) for item in meal.items.all()],
    }


def _validation_response(exc):
    fields = exc.message_dict if hasattr(exc, "message_dict") else {"general": exc.messages}
    return JsonResponse(
        {
            "error": {
                "code": "datos_invalidos",
                "message": "Revisa los datos de la comida e inténtalo nuevamente.",
                "fields": fields,
            }
        },
        status=400,
    )


@router.get("/foods")
def search_foods(request: HttpRequest, q: str = "", limit: int = 20, offset: int = 0):
    limit = min(max(limit, 1), 50)
    offset = max(offset, 0)
    foods = FoodReference.objects.all()
    normalized_query = normalize_food_name(q)
    if normalized_query:
        foods = foods.filter(search_name__icontains=normalized_query)
    total = foods.count()
    results = foods[offset : offset + limit]
    return {
        "results": [_food_payload(food) for food in results],
        "count": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/foods/{food_id}")
def get_food(request: HttpRequest, food_id: int):
    food = get_object_or_404(FoodReference, id=food_id)
    return _food_payload(food)


@router.get("/meals")
def list_meals(request: HttpRequest, date: Date = None):
    selected_date = date or timezone.localdate()
    meals = (
        Meal.objects.filter(owner=request.auth, date=selected_date)
        .prefetch_related("items__food")
        .order_by("category", "created_at", "id")
    )
    return {"date": selected_date.isoformat(), "results": [_meal_payload(meal) for meal in meals]}


@router.post("/meals")
def post_meal(request: HttpRequest, payload: MealCreateIn):
    try:
        meal = create_meal(
            request.auth,
            payload.date,
            payload.category,
            [item.model_dump() for item in payload.items],
        )
    except ValidationError as exc:
        return _validation_response(exc)
    meal = Meal.objects.prefetch_related("items__food").get(pk=meal.pk)
    return JsonResponse(_meal_payload(meal), status=201)


@router.patch("/meals/{meal_id}")
def patch_meal(request: HttpRequest, meal_id: int, payload: MealPatchIn):
    meal = get_object_or_404(
        Meal.objects.filter(owner=request.auth).prefetch_related("items__food"),
        id=meal_id,
    )
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("date") is None or changes.get("category") is None:
        changes = {key: value for key, value in changes.items() if value is not None}
    if "items" in changes and changes["items"] is not None:
        changes["items"] = [item.model_dump() for item in payload.items]
    try:
        meal = update_meal(meal, changes)
    except ValidationError as exc:
        return _validation_response(exc)
    meal = Meal.objects.prefetch_related("items__food").get(pk=meal.pk)
    return _meal_payload(meal)


@router.delete("/meals/{meal_id}")
def delete_meal(request: HttpRequest, meal_id: int):
    meal = get_object_or_404(Meal, id=meal_id, owner=request.auth)
    meal.delete()
    return JsonResponse({"message": "La comida se eliminó."})
