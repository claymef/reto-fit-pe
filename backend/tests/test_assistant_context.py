from types import SimpleNamespace
from unittest.mock import patch

import httpx
from django.test import TestCase, override_settings
from django.utils import timezone
from google.genai.errors import APIError
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from assistant.models import ChatMessage, ChatSession
from assistant.services import generate_answer
from nutrition.models import FoodReference, Meal, MealItem
from training.models import ExerciseSession


class AssistantContextTests(TestCase):
    def setUp(self):
        self.owner = Account.objects.create_user(
            email="asistente@example.com", password="ClaveSegura123!"
        )
        self.other_owner = Account.objects.create_user(
            email="otro-asistente@example.com", password="ClaveSegura123!"
        )
        Profile.objects.create(
            user=self.owner,
            full_name="Ana Rojas",
            sex="mujer",
            age=32,
            height_cm=165,
            current_weight_kg=72,
            goal_weight_kg=65,
            profession="Enfermera",
            work_activity_level="moderado",
            gym_days_per_week=3,
            allergies_restrictions="Maní y lactosa",
            routine_notes="Turnos nocturnos; entrena por las tardes.",
            bmr_kcal=1450,
            base_tdee_kcal=2247.5,
            daily_calorie_goal_kcal=1500,
            protein_goal_g=144,
            carbohydrate_goal_g=90,
            fat_goal_g=41.67,
            is_complete=True,
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )
        self.session = ChatSession.objects.create(
            user=self.owner, title="Conversación de prueba"
        )

    def post_message(self, message, session_id=None):
        return self.client.post(
            f"/api/v1/assistant/sessions/{session_id or self.session.id}/messages",
            data={"message": message},
            content_type="application/json",
        )

    def add_today_records(self):
        today = timezone.localdate()
        food = FoodReference.objects.create(
            source_code="TEST-ASISTENTE",
            name="Comida de prueba",
            category="Prueba",
            kcal_100g=200,
            protein_100g=10,
            carbohydrate_100g=20,
            fat_100g=5,
            source_edition="Fixture",
            source_reference="Dato de prueba",
        )
        meal = Meal.objects.create(
            owner=self.owner, date=today, category=Meal.Category.LUNCH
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
        ExerciseSession.objects.create(
            owner=self.owner,
            date=today,
            kind=ExerciseSession.Kind.CARDIO,
            estimated_kcal=150,
        )

    @override_settings(
        GEMINI_API_KEY="clave-de-prueba",
        GEMINI_MODEL="gemini-3.8-flash",
    )
    @patch("assistant.services.genai.Client")
    def test_first_message_sends_updated_context_and_stores_session_title_and_model(
        self, client_factory
    ):
        self.add_today_records()
        client = client_factory.return_value
        client.models.generate_content.return_value.text = (
            "Prueba una alternativa sin maní ni lactosa."
        )

        response = self.post_message("Sugiere un almuerzo para hoy.")

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(
            client_factory.call_args.kwargs["api_key"], "clave-de-prueba"
        )
        self.assertEqual(
            client_factory.call_args.kwargs["http_options"].timeout, 45_000
        )
        generation = client.models.generate_content.call_args.kwargs
        self.assertEqual(generation["model"], "gemini-3.8-flash")
        self.assertEqual(len(generation["contents"]), 1)
        self.assertEqual(generation["contents"][0].role, "user")
        self.assertEqual(
            generation["contents"][0].parts[0].text,
            "Sugiere un almuerzo para hoy.",
        )
        instruction = generation["config"].system_instruction
        for expected in (
            "Enfermera",
            "moderado",
            "Maní y lactosa",
            "Turnos nocturnos; entrena por las tardes.",
            '"peso_actual_kg": 72.0',
            '"peso_meta_kg": 65.0',
            '"consumed_kcal": 200.0',
            '"exercise_kcal": 150.0',
            '"remaining_kcal": 1450.0',
            '"protein"',
        ):
            self.assertIn(expected, instruction)

        self.session.refresh_from_db()
        self.assertEqual(self.session.title, "Sugiere un almuerzo para hoy.")
        stored_messages = list(self.session.messages.all())
        self.assertEqual([item.role for item in stored_messages], ["user", "assistant"])
        self.assertEqual(stored_messages[1].model_used, "gemini-3.8-flash")
        self.assertEqual(response.json()["messages"][1]["model_used"], "gemini-3.8-flash")

    @override_settings(
        GEMINI_API_KEY="clave-de-prueba",
        GEMINI_MODEL="gemini-3.8-flash",
    )
    @patch("assistant.services.genai.Client")
    def test_multiturn_request_contains_only_latest_16_messages_and_current_message(
        self, client_factory
    ):
        for index in range(18):
            ChatMessage.objects.create(
                session=self.session,
                role="user" if index % 2 == 0 else "assistant",
                content=f"anterior-{index}",
                model_used="gemini-3.8-flash" if index % 2 else "",
            )
        client_factory.return_value.models.generate_content.return_value.text = "Respuesta."

        response = self.post_message("Consulta actual.")

        self.assertEqual(response.status_code, 201, response.content)
        contents = client_factory.return_value.models.generate_content.call_args.kwargs[
            "contents"
        ]
        self.assertEqual(len(contents), 17)
        self.assertEqual(contents[0].parts[0].text, "anterior-2")
        self.assertEqual(contents[-2].parts[0].text, "anterior-17")
        self.assertEqual(
            [item.role for item in contents],
            ["user", "model"] * 8 + ["user"],
        )
        self.assertEqual(contents[-1].role, "user")
        self.assertEqual(contents[-1].parts[0].text, "Consulta actual.")
        self.assertNotIn("anterior-1", [part.text for item in contents for part in item.parts])
        self.assertEqual(self.session.messages.count(), 20)
        self.assertEqual(self.session.title, "Conversación de prueba")

    def test_session_routes_are_owner_scoped_and_allow_rename_and_delete(self):
        other_session = ChatSession.objects.create(
            user=self.other_owner, title="Privada"
        )
        ChatMessage.objects.create(
            session=other_session, role=ChatMessage.Role.USER, content="Secreto."
        )

        listing = self.client.get("/api/v1/assistant/sessions")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual([item["id"] for item in listing.json()["results"]], [self.session.id])

        created = self.client.post(
            "/api/v1/assistant/sessions", data={}, content_type="application/json"
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.assertEqual(created.json()["title"], "Nuevo chat")

        renamed = self.client.patch(
            f"/api/v1/assistant/sessions/{self.session.id}",
            data={"title": "  Ideas para cenar  "},
            content_type="application/json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.assertEqual(renamed.json()["title"], "Ideas para cenar")

        other_id = other_session.id
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.owner).access_token}"
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/assistant/sessions/{other_id}/messages"
            ).status_code,
            404,
        )
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.other_owner).access_token}"
        )
        self.assertEqual(
            self.client.patch(
                f"/api/v1/assistant/sessions/{self.session.id}",
                data={"title": "No autorizado"},
                content_type="application/json",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(f"/api/v1/assistant/sessions/{self.session.id}").status_code,
            404,
        )
        self.assertTrue(ChatSession.objects.filter(pk=self.session.id).exists())
        self.assertEqual(
            self.client.get("/api/v1/assistant/sessions").json()["results"][0]["id"],
            other_session.id,
        )

    @override_settings(GEMINI_API_KEY="")
    def test_missing_api_key_keeps_session_without_persisting_messages(self):
        response = self.post_message("¿Qué puedo comer?")

        self.assertEqual(response.status_code, 503)
        self.assertIn("no está configurado", response.json()["error"]["message"])
        self.assertEqual(self.session.messages.count(), 0)

    @override_settings(
        GEMINI_API_KEY="clave-de-prueba",
        GEMINI_MODEL="gemini-3.8-flash",
        GEMINI_FALLBACK_MODELS=[],
    )
    @patch("assistant.services.genai.Client")
    def test_quota_and_invalid_key_errors_are_translated_to_spanish(self, client_factory):
        client = client_factory.return_value
        client.models.generate_content.side_effect = APIError(
            429, {"message": "quota exceeded"}
        )
        with self.assertLogs("assistant.services", level="WARNING") as captured:
            response = self.post_message("Dame una idea.")
        self.assertEqual(response.status_code, 503)
        self.assertIn("temporalmente saturado", response.json()["error"]["message"])
        self.assertEqual(len(captured.records), 1)
        quota_log = captured.records[0].getMessage()
        self.assertIn("model=gemini-3.8-flash", quota_log)
        self.assertIn("exception_type=APIError", quota_log)
        self.assertIn("http_status=429", quota_log)
        self.assertIn("quota exceeded", quota_log)

        client.models.generate_content.side_effect = APIError(
            401, {"message": "request failed clave-de-prueba"}
        )
        with self.assertLogs("assistant.services", level="WARNING") as captured:
            response = self.post_message("Dame otra idea.")
        self.assertEqual(response.status_code, 503)
        self.assertIn("clave o configuración", response.json()["error"]["message"])
        self.assertIn("http_status=401", captured.output[0])
        self.assertIn("request failed [REDACTED]", captured.output[0])
        self.assertNotIn("clave-de-prueba", captured.output[0])

    @override_settings(
        GEMINI_API_KEY="clave-de-prueba",
        GEMINI_MODEL="gemini-principal",
        GEMINI_FALLBACK_MODELS=["gemini-respaldo-uno", "gemini-respaldo-dos"],
    )
    @patch("assistant.services.genai.Client")
    def test_generate_answer_retries_fallbacks_and_returns_model_used(
        self, client_factory
    ):
        client = client_factory.return_value
        client.models.generate_content.side_effect = [
            APIError(503, {"message": "service unavailable"}),
            APIError(429, {"message": "quota exceeded"}),
            SimpleNamespace(text="Respuesta de respaldo."),
        ]

        with self.assertLogs("assistant.services", level="WARNING") as captured:
            answer, model_used = generate_answer(
                self.owner.profile,
                {"remaining_kcal": 1200},
                "Sugiere una cena.",
            )

        attempted_models = [
            call.kwargs["model"]
            for call in client.models.generate_content.call_args_list
        ]
        self.assertEqual(
            attempted_models,
            ["gemini-principal", "gemini-respaldo-uno", "gemini-respaldo-dos"],
        )
        self.assertEqual(answer, "Respuesta de respaldo.")
        self.assertEqual(model_used, "gemini-respaldo-dos")
        self.assertEqual(len(captured.records), 2)
        self.assertIn("model=gemini-principal", captured.output[0])
        self.assertIn("exception_type=APIError", captured.output[0])
        self.assertIn("http_status=503", captured.output[0])
        self.assertIn("service unavailable", captured.output[0])
        self.assertIn("model=gemini-respaldo-uno", captured.output[1])

    @override_settings(
        GEMINI_API_KEY="clave-de-prueba",
        GEMINI_MODEL="gemini-3.8-flash",
        GEMINI_FALLBACK_MODELS=[],
    )
    @patch("assistant.services.genai.Client")
    def test_timeout_logs_model_and_exact_exception_without_saving_message(
        self, client_factory
    ):
        client_factory.return_value.models.generate_content.side_effect = (
            httpx.ReadTimeout("provider took too long")
        )

        with self.assertLogs("assistant.services", level="WARNING") as captured:
            response = self.post_message("Sugiere una rutina.")

        self.assertEqual(response.status_code, 503)
        self.assertIn("model=gemini-3.8-flash", captured.output[0])
        self.assertIn("exception_type=ReadTimeout", captured.output[0])
        self.assertIn("http_status=n/a", captured.output[0])
        self.assertIn("provider took too long", captured.output[0])
        self.assertEqual(self.session.messages.count(), 0)

    @override_settings(GEMINI_API_KEY="clave-de-prueba")
    @patch("assistant.services.genai.Client")
    def test_provider_failure_does_not_create_partial_messages(self, client_factory):
        client_factory.return_value.models.generate_content.side_effect = APIError(
            500, {"message": "provider failure"}
        )

        response = self.post_message("¿Cómo organizo mi rutina?")
        retry_response = self.post_message("¿Cómo organizo mi rutina?")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(retry_response.status_code, 503)
        self.assertIn("no está disponible", response.json()["error"]["message"])
        self.assertEqual(self.session.messages.count(), 0)

    def test_incomplete_profile_and_client_context_do_not_drive_answers(self):
        profile = self.owner.profile
        profile.is_complete = False
        profile.save(update_fields=["is_complete"])

        response = self.post_message("Sugiere una comida.")

        self.assertEqual(response.status_code, 409)
        self.assertIn("Completa tu perfil", response.json()["error"]["message"])
        self.assertEqual(self.session.messages.count(), 0)
