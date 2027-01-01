from django.test import TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile


class AccountsApiTests(TestCase):
    def test_register_login_and_profile_are_private(self):
        register = self.client.post(
            "/api/v1/auth/register",
            data={
                "email": "nueva-cuenta@example.com",
                "password": "Frase-larga-segura-923!",
                "full_name": "Cuenta Nueva",
            },
            content_type="application/json",
        )
        self.assertEqual(register.status_code, 201, register.content)
        self.assertNotIn("password", register.content.decode().lower())

        login = self.client.post(
            "/api/v1/auth/login",
            data={
                "email": "nueva-cuenta@example.com",
                "password": "Frase-larga-segura-923!",
            },
            content_type="application/json",
        )
        self.assertEqual(login.status_code, 200, login.content)
        self.assertIn("access_token", login.json())
        self.assertTrue(login.cookies["refresh_token"]["httponly"])
        self.assertEqual(login.json()["profile"]["full_name"], "Cuenta Nueva")

        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {login.json()['access_token']}"
        )
        profile = self.client.get("/api/v1/profiles/me")
        self.assertEqual(profile.status_code, 200, profile.content)
        self.assertFalse(profile.json()["is_complete"])
        self.assertIsNone(profile.json()["daily_calorie_goal_kcal"])

    def test_profile_exercise_calorie_mode_is_optional_and_persisted(self):
        owner = Account.objects.create_user(
            email="modo-ejercicio@example.com", password="ClaveSegura123!"
        )
        Profile.objects.create(
            user=owner,
            full_name="Persona",
            sex="hombre",
            age=30,
            height_cm=175,
            current_weight_kg=80,
            goal_weight_kg=70,
            profession="Analista",
            work_activity_level="moderado",
            gym_days_per_week=3,
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(owner).access_token}"
        )
        payload = {
            "full_name": "Persona",
            "sex": "hombre",
            "age": 30,
            "height_cm": 175,
            "current_weight_kg": 80,
            "goal_weight_kg": 70,
            "profession": "Analista",
            "work_activity_level": "moderado",
            "gym_days_per_week": 3,
            "allergies_restrictions": "",
            "routine_notes": "",
            "exercise_calorie_mode": "HALF",
        }
        response = self.client.put(
            "/api/v1/profiles/me",
            data=payload,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["exercise_calorie_mode"], "HALF")
        owner.profile.refresh_from_db()
        self.assertEqual(owner.profile.exercise_calorie_mode, "HALF")

    def test_refresh_rotates_cookie_and_returns_new_access_token(self):
        owner = Account.objects.create_user(
            email="renovacion@example.com", password="Frase-larga-segura-923!"
        )
        refresh = RefreshToken.for_user(owner)
        self.client.cookies["refresh_token"] = str(refresh)

        response = self.client.post(
            "/api/v1/auth/refresh",
            data={},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("access_token", response.json())
        self.assertNotEqual(
            response.cookies["refresh_token"].value,
            str(refresh),
        )
