from datetime import date
from decimal import Decimal

from django.test import TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from nutrition.models import FoodReference, Meal, MealItem
from training.models import ExerciseSession


class TrainingDashboardTests(TestCase):
    def setUp(self):
        self.owner = Account.objects.create_user(
            email="actividad@example.com", password="ClaveSegura123!"
        )
        self.other_owner = Account.objects.create_user(
            email="otra-actividad@example.com", password="ClaveSegura123!"
        )
        Profile.objects.create(
            user=self.owner,
            full_name="Usuario de prueba",
            sex="hombre",
            age=30,
            height_cm=175,
            current_weight_kg=80,
            goal_weight_kg=70,
            profession="Analista",
            work_activity_level="moderado",
            gym_days_per_week=3,
            bmr_kcal=1800,
            base_tdee_kcal=2790,
            daily_calorie_goal_kcal=1690,
            protein_goal_g=160,
            carbohydrate_goal_g=160,
            fat_goal_g=47,
            is_complete=True,
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )

    def test_cardio_manual_and_strength_automatic_estimates_change_balance(self):
        cardio = self.client.post(
            "/api/v1/exercises",
            data={
                "date": "2026-03-10",
                "kind": "cardio",
                "duration_minutes": 30,
                "estimated_kcal": 220,
            },
            content_type="application/json",
        )
        self.assertEqual(cardio.status_code, 201, cardio.content)
        strength = self.client.post(
            "/api/v1/exercises",
            data={
                "date": "2026-03-10",
                "kind": "fuerza",
                "strength_exercises": [
                    {
                        "exercise_name": "Sentadilla",
                        "sets": [{"sets": 3, "repetitions": 10, "weight_kg": 40}],
                    }
                ],
            },
            content_type="application/json",
        )
        self.assertEqual(strength.status_code, 201, strength.content)
        self.assertEqual(strength.json()["estimated_kcal"], 54.43)
        self.assertEqual(strength.json()["duration_minutes"], 7.2)
        self.assertEqual(strength.json()["calorie_mode"], "automatic")

        response = self.client.get("/api/v1/dashboard/daily?date=2026-03-10")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["exercise_kcal"], 274.43)
        self.assertEqual(response.json()["remaining_kcal"], 1964.43)

    def test_dashboard_sums_meals_and_hides_other_users_exercises(self):
        food = FoodReference.objects.create(
            source_code="TEST-DASHBOARD",
            name="Alimento de prueba",
            category="Prueba",
            kcal_100g="200.00",
            protein_100g="10.00",
            carbohydrate_100g="20.00",
            fat_100g="5.00",
            source_edition="Fixture de pruebas",
            source_reference="Referencia ficticia",
        )
        meal = Meal.objects.create(
            owner=self.owner, date=date(2026, 3, 10), category=Meal.Category.BREAKFAST
        )
        MealItem.objects.create(
            meal=meal,
            food=food,
            grams=100,
            kcal_total=200,
            protein_total_g=10,
            carbohydrate_total_g=20,
            fat_total_g=5,
        )
        other_exercise = ExerciseSession.objects.create(
            owner=self.other_owner,
            date=date(2026, 3, 10),
            kind=ExerciseSession.Kind.CARDIO,
            estimated_kcal=500,
        )

        response = self.client.get("/api/v1/dashboard/daily?date=2026-03-10")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["consumed_kcal"], 200)
        self.assertEqual(response.json()["exercise_kcal"], 0)
        self.assertEqual(response.json()["remaining_kcal"], 1490)
        self.assertEqual(response.json()["protein"]["consumed_g"], 10)
        self.assertEqual(
            self.client.get("/api/v1/exercises?date=2026-03-10").json()["results"], []
        )
        self.assertEqual(
            self.client.delete(f"/api/v1/exercises/{other_exercise.id}").status_code, 404
        )

    def test_cardio_calories_are_estimated_from_activity_and_intensity(self):
        response = self.client.post(
            "/api/v1/exercises",
            data={
                "date": "2026-03-10",
                "kind": "cardio",
                "duration_minutes": 30,
                "cardio_activity": "running",
                "intensity": "vigorous",
                "calorie_mode": "automatic",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["estimated_kcal"], 420)
        self.assertEqual(response.json()["cardio_activity"], "running")

    def test_strength_pounds_are_converted_before_calorie_estimation(self):
        response = self.client.post(
            "/api/v1/exercises",
            data={
                "date": "2026-03-10",
                "kind": "fuerza",
                "weight_unit": "lb",
                "intensity": "light",
                "strength_exercises": [
                    {
                        "exercise_name": "Press",
                        "sets": [{"sets": 3, "repetitions": 10, "weight": 100}],
                    }
                ],
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["strength_exercises"][0]["sets"][0]["weight_kg"], 45.36)
        self.assertEqual(response.json()["strength_exercises"][0]["sets"][0]["weight"], 100)
        self.assertEqual(response.json()["estimated_kcal"], 39.31)

    def test_automatic_estimate_requires_profile_weight_and_manual_value_is_preserved(self):
        self.owner.profile.current_weight_kg = None
        self.owner.profile.save(update_fields=["current_weight_kg"])

        automatic = self.client.post(
            "/api/v1/exercises",
            data={
                "date": "2026-03-10",
                "kind": "cardio",
                "duration_minutes": 30,
                "cardio_activity": "walking",
                "calorie_mode": "automatic",
            },
            content_type="application/json",
        )
        self.assertEqual(automatic.status_code, 400, automatic.content)

        manual = self.client.post(
            "/api/v1/exercises",
            data={
                "date": "2026-03-10",
                "kind": "cardio",
                "duration_minutes": 30,
                "estimated_kcal": 123,
                "calorie_mode": "manual",
            },
            content_type="application/json",
        )
        self.assertEqual(manual.status_code, 201, manual.content)
        self.assertEqual(manual.json()["estimated_kcal"], 123)
        self.assertEqual(manual.json()["calorie_mode"], "manual")

    def test_manual_mode_without_calories_falls_back_to_automatic_estimate(self):
        response = self.client.post(
            "/api/v1/exercises",
            data={
                "date": "2026-03-10",
                "kind": "cardio",
                "duration_minutes": 30,
                "cardio_activity": "walking",
                "calorie_mode": "manual",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["estimated_kcal"], 147)
        self.assertEqual(response.json()["calorie_mode"], "automatic")

    def test_editing_cardio_preserves_its_duration_and_updates_estimate(self):
        response = self.client.post(
            "/api/v1/exercises",
            data={
                "date": "2026-03-10",
                "kind": "cardio",
                "duration_minutes": 30,
                "estimated_kcal": 220,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        exercise_id = response.json()["id"]

        response = self.client.patch(
            f"/api/v1/exercises/{exercise_id}",
            data={"estimated_kcal": 300},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["duration_minutes"], 30)
        self.assertEqual(response.json()["estimated_kcal"], 300)
