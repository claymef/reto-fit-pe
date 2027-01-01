from decimal import Decimal

from django.test import SimpleTestCase

from accounts.models import Profile
from accounts.services import ACTIVITY_FACTORS, calculate_profile_targets


class ProfileCalculationTests(SimpleTestCase):
    def build_profile(self, **overrides):
        values = {
            "full_name": "Persona de prueba",
            "sex": "hombre",
            "age": 30,
            "height_cm": Decimal("175"),
            "current_weight_kg": Decimal("80"),
            "goal_weight_kg": Decimal("70"),
            "profession": "Analista",
            "work_activity_level": "moderado",
            "gym_days_per_week": 3,
            "allergies_restrictions": "",
            "routine_notes": "",
            "is_complete": False,
        }
        values.update(overrides)
        return Profile(**values)

    def test_mifflin_st_jeor_and_activity_factors_calculate_targets(self):
        profile = self.build_profile()

        calculate_profile_targets(profile)

        self.assertEqual(profile.bmr_kcal, Decimal("1748.75"))
        self.assertEqual(profile.base_tdee_kcal, Decimal("2710.56"))
        self.assertEqual(profile.daily_calorie_goal_kcal, Decimal("1748.75"))
        self.assertEqual(profile.protein_goal_g, Decimal("160.00"))
        self.assertEqual(profile.fat_goal_g, Decimal("48.58"))
        self.assertEqual(profile.carbohydrate_goal_g, Decimal("167.89"))
        self.assertEqual(
            ACTIVITY_FACTORS,
            {
                "sedentario": Decimal("1.2"),
                "ligero": Decimal("1.375"),
                "moderado": Decimal("1.55"),
                "intenso": Decimal("1.725"),
            },
        )

    def test_calorie_floor_prevents_targets_below_1500(self):
        profile = self.build_profile(
            sex="mujer",
            age=80,
            height_cm=Decimal("150"),
            current_weight_kg=Decimal("25"),
            goal_weight_kg=Decimal("25"),
            work_activity_level="sedentario",
        )

        calculate_profile_targets(profile)

        self.assertEqual(profile.daily_calorie_goal_kcal, Decimal("1500.00"))
        self.assertGreaterEqual(profile.daily_calorie_goal_kcal, Decimal("1500"))
        self.assertEqual(profile.protein_goal_g, Decimal("50.00"))

    def test_incomplete_profile_does_not_keep_stale_targets(self):
        profile = self.build_profile(
            age=None,
            bmr_kcal=Decimal("1800"),
            base_tdee_kcal=Decimal("2500"),
            daily_calorie_goal_kcal=Decimal("1500"),
            protein_goal_g=Decimal("160"),
            carbohydrate_goal_g=Decimal("100"),
            fat_goal_g=Decimal("40"),
        )

        calculate_profile_targets(profile)

        self.assertFalse(profile.is_complete)
        self.assertIsNone(profile.daily_calorie_goal_kcal)
        self.assertIsNone(profile.protein_goal_g)
