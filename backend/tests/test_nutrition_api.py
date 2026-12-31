from datetime import date, datetime
import json
from unittest.mock import MagicMock, patch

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

    def custom_food_payload(self, **overrides):
        return {
            "name": "Barra de cereal",
            "barcode": "7501234567890",
            "brand": "Marca de prueba",
            "input_mode": "per_100g",
            "source_type": "USER_CUSTOM",
            "default_portion_grams": 38,
            "default_portion_label": "1 paquete (38 g)",
            "calories_kcal": 400,
            "protein_g": 8,
            "fat_g": 10,
            "carbs_g": 70,
            "sugars_g": 25,
            "fiber_g": 5,
            "sodium_mg": 180,
            **overrides,
        }

    def post_custom_food(self, payload=None):
        return self.client.post(
            "/api/v1/nutrition/foods/custom",
            data=payload or self.custom_food_payload(),
            content_type="application/json",
        )

    def test_custom_food_per_serving_is_normalized_and_stored_for_owner(self):
        response = self.post_custom_food(
            self.custom_food_payload(
                input_mode="per_serving",
                serving_grams=30,
                default_portion_label="1 paquete (30 g)",
                calories_kcal=120,
                protein_g=3,
                fat_g=4.5,
                carbs_g=15,
                sugars_g=6,
                fiber_g=3,
                sodium_mg=90,
            )
        )

        self.assertEqual(response.status_code, 201, response.content)
        food_id = response.json()["id"]
        self.assertEqual(response.json()["calories_kcal"], 400)
        self.assertEqual(response.json()["protein_g"], 10)
        self.assertEqual(response.json()["fat_g"], 15)
        self.assertEqual(response.json()["carbs_g"], 50)
        self.assertEqual(response.json()["sugars_g"], 20)
        self.assertEqual(response.json()["fiber_g"], 10)
        self.assertEqual(response.json()["sodium_mg"], 300)
        self.assertEqual(response.json()["default_portion_grams"], 30)
        self.assertEqual(FoodReference.objects.get(pk=food_id).created_by, self.owner)
        self.assertTrue(response.json()["can_edit"])

        result = self.client.get("/api/v1/nutrition/foods?type=packaged")
        self.assertEqual(result.status_code, 200, result.content)
        self.assertEqual([item["id"] for item in result.json()["results"]], [food_id])

        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.other_owner).access_token}"
        )
        other_result = self.client.get("/api/v1/nutrition/foods?type=packaged")
        self.assertEqual(other_result.json()["count"], 0)
        self.assertEqual(
            self.client.get(f"/api/v1/nutrition/foods/{food_id}").status_code,
            404,
        )

    def test_custom_food_barcode_is_unique_per_user_and_crud_is_owner_scoped(self):
        created = self.post_custom_food()
        self.assertEqual(created.status_code, 201, created.content)
        food_id = created.json()["id"]

        duplicate = self.post_custom_food()
        self.assertEqual(duplicate.status_code, 400)
        updated = self.client.patch(
            f"/api/v1/nutrition/foods/custom/{food_id}",
            data={"name": "Barra corregida", "calories_kcal": 410},
            content_type="application/json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["name"], "Barra corregida")
        self.assertEqual(updated.json()["calories_kcal"], 410)

        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.other_owner).access_token}"
        )
        other_create = self.post_custom_food()
        self.assertEqual(other_create.status_code, 201, other_create.content)
        self.assertNotEqual(other_create.json()["id"], food_id)
        self.assertEqual(
            self.client.patch(
                f"/api/v1/nutrition/foods/custom/{food_id}",
                data={"name": "No autorizado"},
                content_type="application/json",
            ).status_code,
            404,
        )
        hidden_food = self.client.post(
            "/api/v1/nutrition/meals",
            data={
                "date": "2026-03-10",
                "category": "Almuerzo",
                "items": [{"food_id": food_id, "grams": 38}],
            },
            content_type="application/json",
        )
        self.assertEqual(hidden_food.status_code, 400)
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )
        self.assertEqual(
            self.client.delete(
                f"/api/v1/nutrition/foods/custom/{food_id}"
            ).status_code,
            200,
        )

    @patch("nutrition.services.urlopen")
    def test_barcode_lookup_normalizes_open_food_facts_and_prefer_local_food(self, urlopen):
        product_response = {
            "status": 1,
            "product": {
                "product_name": "Bebida de prueba",
                "brands": "Marca OFF",
                "serving_quantity": "250",
                "serving_size": "1 vaso (250 ml)",
                "nutriments": {
                    "energy-kcal_100g": 42,
                    "proteins_100g": 1.2,
                    "fat_100g": 0.5,
                    "carbohydrates_100g": 8.4,
                    "sugars_100g": 7.8,
                    "fiber_100g": 0.3,
                    "sodium_100g": 0.04,
                },
            },
        }
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps(product_response).encode()
        urlopen.return_value = response

        external = self.client.get(
            "/api/v1/nutrition/foods/barcode/7501234567890"
        )
        self.assertEqual(external.status_code, 200, external.content)
        self.assertEqual(external.json()["status"], "found_external")
        self.assertEqual(external.json()["food"]["name"], "Bebida de prueba")
        self.assertEqual(external.json()["food"]["sodium_mg"], 40)
        self.assertEqual(external.json()["food"]["default_portion_grams"], 250)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("User-agent"), "RetoFitPE/1.0")
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 8)

        local = self.post_custom_food(
            self.custom_food_payload(barcode="7501234567890")
        )
        self.assertEqual(local.status_code, 201, local.content)
        found_local = self.client.get(
            "/api/v1/nutrition/foods/barcode/7501234567890"
        )
        self.assertEqual(found_local.json()["status"], "found_local")
        self.assertEqual(found_local.json()["food"]["id"], local.json()["id"])
        self.assertEqual(urlopen.call_count, 1)

    @patch("nutrition.services.urlopen", side_effect=OSError("offline"))
    def test_barcode_lookup_validates_digits_and_returns_manual_fallback(self, urlopen):
        invalid = self.client.get("/api/v1/nutrition/foods/barcode/1234567")
        self.assertEqual(invalid.status_code, 400)

        fallback = self.client.get(
            "/api/v1/nutrition/foods/barcode/750-1234-5678"
        )
        self.assertEqual(fallback.status_code, 200, fallback.content)
        self.assertEqual(
            fallback.json(),
            {"status": "not_found", "barcode": "75012345678"},
        )
        self.assertEqual(urlopen.call_count, 1)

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
