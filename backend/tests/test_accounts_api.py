from django.test import TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account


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
