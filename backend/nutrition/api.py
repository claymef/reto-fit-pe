from datetime import date as Date, datetime
from decimal import Decimal
from typing import Literal

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Field, Router, Schema

from nutrition.models import (
    DishRecipe,
    FoodReference,
    Meal,
    normalize_food_name,
)
from nutrition.services import (
    create_meal,
    create_meal_from_recipe,
    create_recipe,
    serialize_recipe_totals,
    update_meal,
    update_recipe,
)

router = Router()
MEAL_TYPES = Literal["Desayuno", "Almuerzo", "Cena", "Snack"]


class MealItemIn(Schema):
    food_id: int
    grams: Decimal = Field(..., gt=0, le=10000)


class MealCreateIn(Schema):
    date: Date
    category: MEAL_TYPES
    items: list[MealItemIn] = Field(..., min_length=1, max_length=50)


class MealPatchIn(Schema):
    date: Date | None = None
    category: MEAL_TYPES | None = None
    items: list[MealItemIn] | None = Field(None, min_length=1, max_length=50)


class RecipeIngredientIn(Schema):
    food_id: int
    grams: Decimal = Field(..., gt=0, le=100000)


class RecipeCreateIn(Schema):
    name: str = Field(..., min_length=1, max_length=160)
    servings: Decimal = Field(Decimal("1"), gt=0, le=9999.99)
    notes: str = Field("", max_length=2000)
    ingredients: list[RecipeIngredientIn] = Field(..., min_length=1, max_length=50)


class RecipePatchIn(Schema):
    name: str | None = Field(None, min_length=1, max_length=160)
    servings: Decimal | None = Field(None, gt=0, le=9999.99)
    notes: str | None = Field(None, max_length=2000)
    ingredients: list[RecipeIngredientIn] | None = Field(
        None, min_length=1, max_length=50
    )


class MealFromRecipeIn(Schema):
    recipe_id: int
    servings_consumed: Decimal = Field(..., gt=0, le=10000)
    meal_type: MEAL_TYPES
    date: Date | None = None
    eaten_at: datetime | None = None


def _number(value):
    return float(value) if value is not None else None


def _food_payload(food):
    return {
        "id": food.id,
        "code": food.code,
        "name": food.name,
        "group_code": food.group_code,
        "group_name": food.group_name,
        "is_prepared_dish": food.is_prepared_dish,
        "dish_category": food.dish_category,
        "calories_kcal": _number(food.calories_kcal),
        "protein_g": _number(food.protein_g),
        "fat_g": _number(food.fat_g),
        "carbs_g": _number(food.carbs_g),
        "fiber_g": _number(food.fiber_g),
        "iron_mg": _number(food.iron_mg),
        "calcium_mg": _number(food.calcium_mg),
        "sodium_mg": _number(food.sodium_mg),
        "potassium_mg": _number(food.potassium_mg),
        "vitamin_c_mg": _number(food.vitamin_c_mg),
        "vitamin_a_ug": _number(food.vitamin_a_ug),
        "default_portion_grams": _number(food.default_portion_grams),
        "default_portion_label": food.default_portion_label,
        "source_citation": food.source_citation,
        # Kept for clients that consume the original food payload shape.
        "source_code": food.code,
        "category": food.group_name,
        "kcal_100g": _number(food.calories_kcal),
        "protein_100g": _number(food.protein_g),
        "carbohydrate_100g": _number(food.carbs_g),
        "fat_100g": _number(food.fat_g),
        "source_edition": food.source_citation,
        "source_reference": food.code,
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
        "fiber_total_g": _number(item.fiber_total_g),
    }


def _meal_payload(meal):
    return {
        "id": meal.id,
        "date": meal.date.isoformat(),
        "eaten_at": meal.eaten_at.isoformat() if meal.eaten_at else None,
        "category": meal.category,
        "created_at": meal.created_at.isoformat(),
        "items": [_meal_item_payload(item) for item in meal.items.all()],
    }


def _recipe_payload(recipe):
    totals = serialize_recipe_totals(recipe)
    return {
        "id": recipe.id,
        "name": recipe.name,
        "servings": _number(recipe.servings),
        "notes": recipe.notes,
        "is_base": recipe.user_id is None,
        "ingredients": [
            {
                "id": ingredient.id,
                "food": _food_payload(ingredient.food),
                "food_id": ingredient.food_id,
                "grams": _number(ingredient.grams),
            }
            for ingredient in recipe.ingredients.select_related("food")
        ],
        "totals": {key: _number(value) for key, value in totals["totals"].items()},
        "per_serving": {
            key: _number(value) for key, value in totals["per_serving"].items()
        },
        "created_at": recipe.created_at.isoformat(),
        "updated_at": recipe.updated_at.isoformat(),
    }


def _validation_response(exc):
    fields = exc.message_dict if hasattr(exc, "message_dict") else {"general": exc.messages}
    return JsonResponse(
        {
            "error": {
                "code": "datos_invalidos",
                "message": "Revisa los datos e inténtalo nuevamente.",
                "fields": fields,
            }
        },
        status=400,
    )


@router.get("/foods")
def search_foods(
    request: HttpRequest,
    q: str = "",
    type: Literal["ingredient", "prepared"] | None = None,
    group_code: str | None = None,
    dish_category: Literal["ENTRADAS", "SEGUNDOS"] | None = None,
    limit: int = 20,
    offset: int = 0,
):
    limit = min(max(limit, 1), 50)
    offset = max(offset, 0)
    foods = FoodReference.objects.all()
    normalized_query = normalize_food_name(q)
    if normalized_query:
        foods = foods.filter(search_name__icontains=normalized_query)
    if type == "ingredient":
        foods = foods.filter(is_prepared_dish=False)
    elif type == "prepared":
        foods = foods.filter(is_prepared_dish=True)
    if group_code:
        foods = foods.filter(group_code__iexact=group_code.strip())
    if dish_category:
        foods = foods.filter(dish_category=dish_category)
    total = foods.count()
    results = foods[offset : offset + limit]
    return {
        "results": [_food_payload(food) for food in results],
        "count": total,
        "limit": limit,
        "offset": offset,
        "next_offset": offset + limit if offset + limit < total else None,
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
    return {
        "date": selected_date.isoformat(),
        "results": [_meal_payload(meal) for meal in meals],
    }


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


@router.post("/meals/from-recipe")
def post_meal_from_recipe(request: HttpRequest, payload: MealFromRecipeIn):
    recipe = get_object_or_404(
        DishRecipe.objects.filter(Q(user__isnull=True) | Q(user=request.auth)),
        pk=payload.recipe_id,
    )
    meal_date = payload.date or (
        timezone.localtime(payload.eaten_at).date()
        if payload.eaten_at and timezone.is_aware(payload.eaten_at)
        else payload.eaten_at.date()
        if payload.eaten_at
        else timezone.localdate()
    )
    try:
        meal = create_meal_from_recipe(
            request.auth,
            recipe,
            payload.servings_consumed,
            meal_date,
            payload.meal_type,
            payload.eaten_at,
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
    changes = {key: value for key, value in changes.items() if value is not None}
    if "items" in changes:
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


def _available_recipes(owner):
    return DishRecipe.objects.filter(
        Q(user__isnull=True) | Q(user=owner)
    ).prefetch_related("ingredients__food")


@router.get("/recipes")
def list_recipes(request: HttpRequest):
    return {"results": [_recipe_payload(recipe) for recipe in _available_recipes(request.auth)]}


@router.post("/recipes")
def post_recipe(request: HttpRequest, payload: RecipeCreateIn):
    try:
        recipe = create_recipe(
            request.auth,
            {
                **payload.model_dump(exclude={"ingredients"}),
                "ingredients": [item.model_dump() for item in payload.ingredients],
            },
        )
    except ValidationError as exc:
        return _validation_response(exc)
    recipe = _available_recipes(request.auth).get(pk=recipe.pk)
    return JsonResponse(_recipe_payload(recipe), status=201)


@router.get("/recipes/{recipe_id}")
def get_recipe(request: HttpRequest, recipe_id: int):
    recipe = get_object_or_404(_available_recipes(request.auth), pk=recipe_id)
    return _recipe_payload(recipe)


@router.patch("/recipes/{recipe_id}")
def patch_recipe(request: HttpRequest, recipe_id: int, payload: RecipePatchIn):
    recipe = get_object_or_404(
        DishRecipe.objects.filter(user=request.auth).prefetch_related("ingredients__food"),
        pk=recipe_id,
    )
    changes = payload.model_dump(exclude_unset=True)
    changes = {key: value for key, value in changes.items() if value is not None}
    if "ingredients" in changes:
        changes["ingredients"] = [item.model_dump() for item in payload.ingredients]
    try:
        recipe = update_recipe(recipe, changes)
    except ValidationError as exc:
        return _validation_response(exc)
    recipe = _available_recipes(request.auth).get(pk=recipe.pk)
    return _recipe_payload(recipe)


@router.delete("/recipes/{recipe_id}")
def delete_recipe(request: HttpRequest, recipe_id: int):
    recipe = get_object_or_404(DishRecipe, pk=recipe_id, user=request.auth)
    recipe.delete()
    return JsonResponse({"message": "La receta se eliminó."})
