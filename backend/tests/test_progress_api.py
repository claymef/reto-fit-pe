from datetime import date, datetime, timezone
from decimal import Decimal

from django.test import TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from progress.models import WeighIn


class ProgressApiTests(TestCase):
    def setUp(self):
        self.owner = Account.objects.create_user(
            email="progreso@example.com", password="ClaveSegura123!"
        )
        self.other_owner = Account.objects.create_user(
            email="otro-progreso@example.com", password="ClaveSegura123!"
        )
        self.profile = Profile.objects.create(
            user=self.owner,
            full_name="Persona de progreso",
            sex="hombre",
            age=30,
            height_cm=175,
            current_weight_kg=80,
            goal_weight_kg=70,
            profession="Analista",
            work_activity_level="moderado",
            gym_days_per_week=3,
            allergies_restrictions="",
            routine_notes="",
            bmr_kcal=1748.75,
            base_tdee_kcal=2700.56,
            daily_calorie_goal_kcal=1600.56,
            protein_goal_g=160,
            carbohydrate_goal_g=139.9,
            fat_goal_g=44.46,
            is_complete=True,
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )

    def post_weigh_in(self, measurement_date, weight):
        return self.client.post(
            "/api/v1/weigh-ins",
            data={"date": measurement_date, "weight_kg": weight},
            content_type="application/json",
        )

    def test_latest_weigh_in_updates_profile_and_recalculates_macros(self):
        older = self.post_weigh_in("2026-03-01", "82")
        latest = self.post_weigh_in("2026-03-10", "78")

        self.assertEqual(older.status_code, 201, older.content)
        self.assertEqual(latest.status_code, 201, latest.content)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.current_weight_kg, Decimal("78.00"))
        self.assertEqual(self.profile.protein_goal_g, Decimal("156.00"))

    def test_editing_and_deleting_latest_syncs_to_next_weigh_in(self):
        self.post_weigh_in("2026-03-01", "82")
        latest = self.post_weigh_in("2026-03-10", "78").json()

        edited = self.client.patch(
            f"/api/v1/weigh-ins/{latest['id']}",
            data={"date": "2026-03-01", "weight_kg": "79"},
            content_type="application/json",
        )
        self.assertEqual(edited.status_code, 200, edited.content)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.current_weight_kg, Decimal("79.00"))

        deleted = self.client.delete(f"/api/v1/weigh-ins/{latest['id']}")
        self.assertEqual(deleted.status_code, 200, deleted.content)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.current_weight_kg, Decimal("82.00"))

    def test_history_is_chronological_filterable_and_ties_use_creation_time(self):
        first = WeighIn.objects.create(
            owner=self.owner, measurement_date=date(2026, 3, 10), weight_kg=80
        )
        second = WeighIn.objects.create(
            owner=self.owner, measurement_date=date(2026, 3, 10), weight_kg=79
        )
        third = WeighIn.objects.create(
            owner=self.owner, measurement_date=date(2026, 3, 1), weight_kg=81
        )
        WeighIn.objects.filter(pk=first.pk).update(
            created_at=datetime(2026, 3, 10, 8, tzinfo=timezone.utc)
        )
        WeighIn.objects.filter(pk=second.pk).update(
            created_at=datetime(2026, 3, 10, 9, tzinfo=timezone.utc)
        )

        response = self.client.get("/api/v1/weigh-ins")
        self.assertEqual(response.status_code, 200, response.content)
        results = response.json()["results"]
        self.assertEqual([item["id"] for item in results], [third.id, first.id, second.id])

        filtered = self.client.get(
            "/api/v1/weigh-ins?start_date=2026-03-10&end_date=2026-03-10"
        )
        self.assertEqual([item["id"] for item in filtered.json()["results"]], [first.id, second.id])

    def test_other_account_cannot_read_or_change_weigh_in(self):
        weigh_in = WeighIn.objects.create(
            owner=self.owner, measurement_date=date(2026, 3, 10), weight_kg=78
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.other_owner).access_token}"
        )

        self.assertEqual(self.client.get("/api/v1/weigh-ins").json()["results"], [])
        self.assertEqual(
            self.client.patch(
                f"/api/v1/weigh-ins/{weigh_in.id}",
                data={"weight_kg": 60},
                content_type="application/json",
            ).status_code,
            404,
        )
        self.assertTrue(WeighIn.objects.filter(pk=weigh_in.id).exists())

    def test_invalid_weight_and_reversed_date_range_are_rejected(self):
        invalid_weight = self.post_weigh_in("2026-03-10", "10")
        reversed_range = self.client.get(
            "/api/v1/weigh-ins?start_date=2026-03-11&end_date=2026-03-01"
        )

        self.assertEqual(invalid_weight.status_code, 400)
        self.assertEqual(reversed_range.status_code, 400)
        self.assertEqual(WeighIn.objects.count(), 0)
