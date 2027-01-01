from datetime import date, timedelta
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from nutrition.models import FoodReference, Meal, MealItem
from progress.models import WeighIn
from progress.weight_projection import (
    calculate_ema,
    calculate_days_to_goal,
    consolidate_daily_weights,
    interpolate_daily_weights,
    linear_regression,
)


class WeightProjectionMathTests(SimpleTestCase):
    def test_interpolation_and_ema_are_continuous(self):
        records = [
            SimpleNamespace(measurement_date=date(2026, 1, 1), weight_kg=80),
            SimpleNamespace(measurement_date=date(2026, 1, 3), weight_kg=78),
        ]
        consolidated = consolidate_daily_weights(records)
        points = interpolate_daily_weights(consolidated)
        ema = calculate_ema(points)

        self.assertEqual(len(points), 3)
        self.assertTrue(points[1]["is_interpolated"])
        self.assertFalse(points[2]["is_interpolated"])
        self.assertEqual(points[1]["weight"], 79)
        self.assertEqual(ema[-1]["trend_weight"], 79.44)

    def test_linear_regression_recovers_slope_and_intercept(self):
        regression = linear_regression([(0, 80), (7, 79), (14, 78)])
        self.assertAlmostEqual(regression["slope"], -1 / 7)
        self.assertAlmostEqual(regression["intercept"], 80)

    def test_duplicate_day_uses_average_weight(self):
        records = [
            SimpleNamespace(measurement_date=date(2026, 1, 1), weight_kg=80),
            SimpleNamespace(measurement_date=date(2026, 1, 1), weight_kg=78),
        ]
        self.assertEqual(consolidate_daily_weights(records), [(date(2026, 1, 1), 79)])

    def test_days_to_goal_uses_signed_deficit_and_ceil(self):
        self.assertEqual(calculate_days_to_goal(70, 65, 400, -1), 97)
        self.assertIsNone(calculate_days_to_goal(70, 65, -100, -1))
        self.assertIsNone(calculate_days_to_goal(70, 65, 0, -1))
        self.assertEqual(calculate_days_to_goal(65, 70, -400, 1), 97)


class WeightProjectionApiTests(TestCase):
    def setUp(self):
        self.owner = Account.objects.create_user(
            email="proyeccion@example.com", password="ClaveSegura123!"
        )
        self.profile = Profile.objects.create(
            user=self.owner,
            full_name="Persona",
            sex="hombre",
            age=30,
            height_cm=175,
            current_weight_kg=70,
            goal_weight_kg=65,
            profession="Analista",
            work_activity_level="moderado",
            gym_days_per_week=3,
            bmr_kcal=1748,
            base_tdee_kcal=2700,
            daily_calorie_goal_kcal=1600,
            is_complete=True,
        )
        self.food = FoodReference.objects.create(
            code="TEST-WEIGHT-FORECAST",
            name="Alimento de prueba para pronóstico",
            group_code="A",
            group_name="Prueba",
            calories_kcal="100",
            source_citation="Fixture de pruebas",
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )

    def _add_nutrition_logs(self, consumed_kcal, *, exercise_kcal=0, days=3):
        from training.models import ExerciseSession

        today = timezone.localdate()
        for offset in range(days):
            logged_date = today - timedelta(days=offset)
            meal = Meal.objects.create(
                owner=self.owner,
                date=logged_date,
                category=Meal.Category.BREAKFAST,
            )
            MealItem.objects.create(
                meal=meal,
                food=self.food,
                grams=100,
                kcal_total=consumed_kcal,
                protein_total_g=0,
                carbohydrate_total_g=0,
                fat_total_g=0,
            )
            if exercise_kcal:
                ExerciseSession.objects.create(
                    owner=self.owner,
                    date=logged_date,
                    kind=ExerciseSession.Kind.CARDIO,
                    estimated_kcal=exercise_kcal,
                )

    def _forecast(self):
        response = self.client.get("/api/v1/progress/weight-projection")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["execution_forecast"]

    def test_execution_forecast_faster_than_plan_includes_execution_curve(self):
        self.profile.daily_calorie_goal_kcal = 2300
        self.profile.save(update_fields=["daily_calorie_goal_kcal"])
        self._add_nutrition_logs(1900, exercise_kcal=400)

        forecast = self._forecast()

        self.assertEqual(forecast["status"], "available")
        self.assertEqual(forecast["avg_consumed_kcal"], 1900)
        self.assertEqual(forecast["avg_exercise_kcal"], 400)
        self.assertEqual(forecast["effective_daily_deficit_kcal"], 1200)
        self.assertEqual(forecast["trend_label"], "faster")
        self.assertGreater(forecast["days_saved_or_added"], 0)
        self.assertEqual(
            len(forecast["execution_projection_series"]),
            forecast["real_execution_days_to_goal"] + 1,
        )

    def test_execution_forecast_excludes_compensated_exercise_in_full_mode(self):
        self.profile.daily_calorie_goal_kcal = 2300
        self.profile.exercise_calorie_mode = "FULL"
        self.profile.save(
            update_fields=["daily_calorie_goal_kcal", "exercise_calorie_mode"]
        )
        self._add_nutrition_logs(1900, exercise_kcal=400)

        forecast = self._forecast()

        self.assertEqual(forecast["uncompensated_exercise_kcal_avg"], 0)
        self.assertEqual(forecast["effective_daily_deficit_kcal"], 800)

        self.profile.exercise_calorie_mode = "HALF"
        self.profile.save(update_fields=["exercise_calorie_mode"])
        half_mode_forecast = self._forecast()
        self.assertEqual(half_mode_forecast["uncompensated_exercise_kcal_avg"], 200)
        self.assertEqual(half_mode_forecast["effective_daily_deficit_kcal"], 1000)

    def test_execution_forecast_slower_than_plan(self):
        self.profile.daily_calorie_goal_kcal = 2300
        self.profile.save(update_fields=["daily_calorie_goal_kcal"])
        self._add_nutrition_logs(2500)

        forecast = self._forecast()

        self.assertEqual(forecast["trend_label"], "slower")
        self.assertLess(forecast["days_saved_or_added"], 0)
        self.assertIsNotNone(forecast["real_execution_target_date"])

    def test_execution_forecast_opposite_direction_has_no_target_date(self):
        self.profile.daily_calorie_goal_kcal = 2300
        self.profile.save(update_fields=["daily_calorie_goal_kcal"])
        self._add_nutrition_logs(2800)

        forecast = self._forecast()

        self.assertEqual(forecast["trend_label"], "moving_away")
        self.assertIsNone(forecast["planned_target_date"])
        self.assertIsNone(forecast["real_execution_target_date"])
        self.assertEqual(forecast["execution_projection_series"], [])

    def test_execution_forecast_requires_three_logged_days(self):
        self._add_nutrition_logs(1900, days=2)

        forecast = self._forecast()

        self.assertEqual(forecast["status"], "insufficient_logs")
        self.assertEqual(forecast["trend_label"], "insufficient_logs")
        self.assertIn("al menos 3 días", forecast["message"])

    def test_execution_forecast_goal_reached_precedes_insufficient_logs(self):
        self.profile.current_weight_kg = 65
        self.profile.save(update_fields=["current_weight_kg"])

        forecast = self._forecast()

        self.assertEqual(forecast["status"], "goal_reached")
        self.assertEqual(forecast["trend_label"], "goal_reached")
        self.assertEqual(forecast["real_execution_days_to_goal"], 0)

    def test_execution_forecast_warns_for_aggressive_pace_or_low_intake(self):
        self.profile.daily_calorie_goal_kcal = 2300
        self.profile.save(update_fields=["daily_calorie_goal_kcal"])
        self._add_nutrition_logs(1500, exercise_kcal=400)

        forecast = self._forecast()

        self.assertEqual(forecast["pace_health_status"], "aggressive_warning")
        self.assertIn("fatiga", forecast["pace_health_note"])

    def test_insufficient_data_status_is_clear(self):
        WeighIn.objects.create(owner=self.owner, measurement_date=date(2026, 3, 1), weight_kg=70)
        WeighIn.objects.create(owner=self.owner, measurement_date=date(2026, 3, 3), weight_kg=69.8)
        response = self.client.get("/api/v1/progress/weight-projection")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "insufficient_data")
        self.assertIsNone(response.json()["projected_target_date"])
        self.assertEqual(response.json()["extrapolation_series"], [])

    def test_real_projection_returns_series_and_goal(self):
        today = date.today()
        for offset in range(14):
            WeighIn.objects.create(
                owner=self.owner,
                measurement_date=today - timedelta(days=13) + timedelta(days=offset),
                weight_kg=round(72 - offset * 0.1, 2),
            )
        response = self.client.get("/api/v1/progress/weight-projection")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn(data["status"], {
            "on_track",
            "slower_than_ideal",
            "faster_than_ideal",
            "stalled_or_opposite",
            "goal_reached",
            "horizon_exceeded",
        })
        self.assertIsNotNone(data["start_weight_kg"])
        self.assertTrue(len(data["interpolated_and_trend_series"]) >= 14)

    def test_goal_reached_status(self):
        today = date.today()
        for offset in range(10):
            WeighIn.objects.create(
                owner=self.owner,
                measurement_date=today - timedelta(days=9) + timedelta(days=offset),
                weight_kg=70 - offset * 1.2,
            )
        response = self.client.get("/api/v1/progress/weight-projection")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["status"],
            "goal_reached",
            response.json(),
        )
