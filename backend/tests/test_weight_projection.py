from datetime import date, timedelta
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from progress.models import WeighIn
from progress.weight_projection import (
    calculate_ema,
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
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )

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
