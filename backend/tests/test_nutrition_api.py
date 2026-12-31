from datetime import date, datetime

from django.test import TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account
from nutrition.models import DishIngredient, DishRecipe, FoodReference, Meal, MealItem


class NutritionApiTests(TestCase):
    def setUp(self):
        self.owner = Account.objects.create_user(
            email="comidas@example.com", password="ClaveSegura123!"
        )
        self.other_owner = Account.objects.create_user(
            email="otra@example.com", password="ClaveSegura123!"
        )
        self.food = FoodReference.objects.create(
            code="TEST-FOOD",
            name="Alimento de prueba",
            group_code="A",
            group_name="Prueba",
            calories_kcal="120.00",
            protein_g="10.00",
            carbs_g="20.00",
            fat_g="3.00",
            source_citation="Fixture de pruebas",
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )

    def test_meal_uses_per_100g_values_and_updates_snapshot_on_edit(self):
        response = self.client.post(
            "/api/v1/nutrition/meals",
            data={
                "date": "2026-03-10",
                "category": "Almuerzo",
                "items": [{"food_id": self.food.id, "grams": 150}],
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        meal_id = response.json()["id"]
        item = response.json()["items"][0]
        self.assertEqual(item["kcal_total"], 180)
        self.assertEqual(item["protein_total_g"], 15)
        self.assertEqual(item["carbohydrate_total_g"], 30)
        self.assertEqual(item["fat_total_g"], 4.5)

        response = self.client.patch(
            f"/api/v1/nutrition/meals/{meal_id}",
            data={"items": [{"food_id": self.food.id, "grams": 50}]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        item = response.json()["items"][0]
        self.assertEqual(item["kcal_total"], 60)
        self.assertEqual(item["protein_total_g"], 5)
        self.assertEqual(self.client.delete(f"/api/v1/nutrition/meals/{meal_id}").status_code, 200)
        self.assertFalse(Meal.objects.filter(pk=meal_id).exists())

    def test_other_account_cannot_read_or_delete_meal(self):
        meal = Meal.objects.create(
            owner=self.owner, date=date(2026, 3, 10), category=Meal.Category.LUNCH
        )
        MealItem.objects.create(
            meal=meal,
            food=self.food,
            grams=100,
            kcal_total=120,
            protein_total_g=10,
            carbohydrate_total_g=20,
            fat_total_g=3,
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.other_owner).access_token}"
        )

        self.assertEqual(self.client.get("/api/v1/nutrition/meals?date=2026-03-10").json()["results"], [])
        self.assertEqual(self.client.delete(f"/api/v1/nutrition/meals/{meal.id}").status_code, 404)
        self.assertTrue(Meal.objects.filter(pk=meal.id).exists())

    def test_food_search_matches_without_diacritics(self):
        self.food.name = "Maíz morado"
        self.food.save()

        response = self.client.get("/api/v1/nutrition/foods?q=MAIZ%20morado")

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["name"], "Maíz morado")

    def test_food_search_filters_type_group_category_and_paginates(self):
        prepared = FoodReference.objects.create(
            code="TEST-DISH",
            name="Sopa preparada",
            group_code="S",
            group_name="Alimentos preparados",
            is_prepared_dish=True,
            dish_category="ENTRADAS",
            calories_kcal=50,
        )
        response = self.client.get(
            "/api/v1/nutrition/foods?type=prepared&group_code=s"
            "&dish_category=ENTRADAS&limit=1&offset=0"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["id"], prepared.id)
        self.assertIsNone(response.json()["next_offset"])

        response = self.client.get("/api/v1/nutrition/foods?type=ingredient")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(any(row["is_prepared_dish"] for row in response.json()["results"]))

    def test_recipe_crud_exposes_system_and_own_recipes_only(self):
        base_recipe = DishRecipe.objects.create(user=None, name="Base", servings=2)
        DishIngredient.objects.create(recipe=base_recipe, food=self.food, grams=100)
        other_recipe = DishRecipe.objects.create(user=self.other_owner, name="Privada")
        DishIngredient.objects.create(recipe=other_recipe, food=self.food, grams=50)

        response = self.client.post(
            "/api/v1/nutrition/recipes",
            data={
                "name": "Mi receta",
                "servings": 2,
                "ingredients": [{"food_id": self.food.id, "grams": 200}],
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        recipe_id = response.json()["id"]
        self.assertEqual(response.json()["totals"]["calories_kcal"], 240)
        self.assertEqual(response.json()["per_serving"]["calories_kcal"], 120)
        self.assertFalse(response.json()["is_base"])

        listing = self.client.get("/api/v1/nutrition/recipes")
        self.assertEqual(listing.status_code, 200, listing.content)
        self.assertEqual(
            {recipe["name"] for recipe in listing.json()["results"]},
            {"Base", "Mi receta"},
        )
        self.assertEqual(
            self.client.patch(
                f"/api/v1/nutrition/recipes/{base_recipe.id}",
                data={"name": "No permitido"},
                content_type="application/json",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.patch(
                f"/api/v1/nutrition/recipes/{other_recipe.id}",
                data={"name": "No permitido"},
                content_type="application/json",
            ).status_code,
            404,
        )
        updated = self.client.patch(
            f"/api/v1/nutrition/recipes/{recipe_id}",
            data={"name": "Receta actualizada"},
            content_type="application/json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["name"], "Receta actualizada")
        self.assertEqual(
            self.client.delete(f"/api/v1/nutrition/recipes/{recipe_id}").status_code,
            200,
        )
        self.assertTrue(DishRecipe.objects.filter(pk=base_recipe.id).exists())
        self.assertTrue(DishRecipe.objects.filter(pk=other_recipe.id).exists())

    def test_meal_from_recipe_scales_ingredients_and_uses_private_scope(self):
        recipe = DishRecipe.objects.create(user=self.owner, name="Porciones", servings=2)
        DishIngredient.objects.create(recipe=recipe, food=self.food, grams=100)
        private_recipe = DishRecipe.objects.create(
            user=self.other_owner, name="Receta privada"
        )

        denied = self.client.post(
            "/api/v1/nutrition/meals/from-recipe",
            data={
                "recipe_id": private_recipe.id,
                "servings_consumed": 1,
                "meal_type": "Almuerzo",
            },
            content_type="application/json",
        )
        self.assertEqual(denied.status_code, 404)

        response = self.client.post(
            "/api/v1/nutrition/meals/from-recipe",
            data={
                "recipe_id": recipe.id,
                "servings_consumed": 0.5,
                "meal_type": "Almuerzo",
                "date": "2026-03-10",
                "eaten_at": "2026-03-10T12:30:00-05:00",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["items"][0]["grams"], 25)
        self.assertEqual(response.json()["items"][0]["kcal_total"], 30)
        self.assertEqual(
            datetime.fromisoformat(response.json()["eaten_at"]).timestamp(),
            datetime.fromisoformat("2026-03-10T12:30:00-05:00").timestamp(),
        )
