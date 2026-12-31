from datetime import date

from django.test import TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account
from nutrition.models import FoodReference, Meal, MealItem


class NutritionApiTests(TestCase):
    def setUp(self):
        self.owner = Account.objects.create_user(
            email="comidas@example.com", password="ClaveSegura123!"
        )
        self.other_owner = Account.objects.create_user(
            email="otra@example.com", password="ClaveSegura123!"
        )
        self.food = FoodReference.objects.create(
            source_code="TEST-FOOD",
            name="Alimento de prueba",
            category="Prueba",
            kcal_100g="120.00",
            protein_100g="10.00",
            carbohydrate_100g="20.00",
            fat_100g="3.00",
            source_edition="Fixture de pruebas",
            source_reference="Referencia ficticia",
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )

    def test_meal_uses_per_100g_values_and_updates_snapshot_on_edit(self):
        response = self.client.post(
            "/api/v1/meals",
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
            f"/api/v1/meals/{meal_id}",
            data={"items": [{"food_id": self.food.id, "grams": 50}]},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        item = response.json()["items"][0]
        self.assertEqual(item["kcal_total"], 60)
        self.assertEqual(item["protein_total_g"], 5)
        self.assertEqual(self.client.delete(f"/api/v1/meals/{meal_id}").status_code, 200)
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

        self.assertEqual(self.client.get("/api/v1/meals?date=2026-03-10").json()["results"], [])
        self.assertEqual(self.client.delete(f"/api/v1/meals/{meal.id}").status_code, 404)
        self.assertTrue(Meal.objects.filter(pk=meal.id).exists())

    def test_food_search_matches_without_diacritics(self):
        self.food.name = "Maíz morado"
        self.food.save()

        response = self.client.get("/api/v1/foods?q=MAIZ%20morado")

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["count"], 1)
        self.assertEqual(response.json()["results"][0]["name"], "Maíz morado")
