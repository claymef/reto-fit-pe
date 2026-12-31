from types import SimpleNamespace
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from google.genai.errors import APIError
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from assistant.models import AssistantMessage, Conversation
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
    def test_chat_sends_full_authenticated_profile_and_daily_summary(self, client_factory):
        self.add_today_records()
        client = client_factory.return_value
        client.models.generate_content.return_value.text = "Prueba una alternativa sin maní ni lactosa."

        response = self.client.post(
            "/api/v1/assistant/chat",
            data={
                "message": "Sugiere un almuerzo para hoy.",
                "context": {
                    "profesion": "Cliente falsa",
                    "alergias_restricciones": "ninguna",
                },
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(
            client_factory.call_args.kwargs,
            {"api_key": "clave-de-prueba"},
        )
        self.assertEqual(
            client.models.generate_content.call_args.kwargs["model"],
            "gemini-3.8-flash",
        )
        prompt = client.models.generate_content.call_args.kwargs["contents"]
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
            self.assertIn(expected, prompt)
        self.assertNotIn("Cliente falsa", prompt)
        conversation = Conversation.objects.get(owner=self.owner)
        self.assertEqual(conversation.messages.count(), 2)
        self.assertEqual(
            list(conversation.messages.values_list("role", flat=True)),
            [AssistantMessage.Role.USER, AssistantMessage.Role.ASSISTANT],
        )

    @override_settings(GEMINI_API_KEY="")
    def test_missing_api_key_returns_clear_error_without_persisting_messages(self):
        response = self.client.post(
            "/api/v1/assistant/chat",
            data={"message": "¿Qué puedo comer?"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("no está configurado", response.json()["error"]["message"])
        self.assertEqual(Conversation.objects.count(), 0)

    @override_settings(
        GEMINI_API_KEY="clave-de-prueba",
        GEMINI_FALLBACK_MODELS=[],
    )
    @patch("assistant.services.genai.Client")
    def test_quota_and_invalid_key_errors_are_translated_to_spanish(self, client_factory):
        client = client_factory.return_value
        client.models.generate_content.side_effect = APIError(
            429, {"message": "quota exceeded"}
        )
        with self.assertLogs("assistant.services", level="WARNING") as captured:
            response = self.client.post(
                "/api/v1/assistant/chat",
                data={"message": "Dame una idea."},
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 503)
        self.assertIn("temporalmente saturado", response.json()["error"]["message"])
        self.assertEqual(
            [record.levelname for record in captured.records],
            ["WARNING", "ERROR"],
        )
        self.assertEqual(Conversation.objects.count(), 0)

        client.models.generate_content.side_effect = APIError(
            401, {"message": "invalid API key"}
        )
        response = self.client.post(
            "/api/v1/assistant/chat",
            data={"message": "Dame otra idea."},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 503)
        self.assertIn("clave o configuración", response.json()["error"]["message"])
        self.assertNotIn("invalid API key", response.content.decode())

    @override_settings(
        GEMINI_API_KEY="clave-de-prueba",
        GEMINI_MODEL="gemini-principal",
        GEMINI_FALLBACK_MODELS=["gemini-respaldo-uno", "gemini-respaldo-dos"],
    )
    @patch("assistant.services.genai.Client")
    def test_generate_answer_retries_429_and_503_models_in_configured_order(
        self, client_factory
    ):
        client = client_factory.return_value
        client.models.generate_content.side_effect = [
            APIError(503, {"message": "service unavailable"}),
            APIError(429, {"message": "quota exceeded"}),
            SimpleNamespace(text="Respuesta de respaldo."),
        ]

        with self.assertLogs("assistant.services", level="WARNING") as captured:
            answer = generate_answer(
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
        self.assertEqual(len(captured.records), 2)
        self.assertEqual(
            [record.levelname for record in captured.records],
            ["WARNING", "WARNING"],
        )

    @override_settings(
        GEMINI_API_KEY="clave-de-prueba",
        GEMINI_MODEL="gemini-principal",
        GEMINI_FALLBACK_MODELS=["gemini-respaldo"],
    )
    @patch("assistant.services.genai.Client")
    def test_exhausted_transient_fallback_logs_exception_and_returns_spanish_503(
        self, client_factory
    ):
        client_factory.return_value.models.generate_content.side_effect = [
            APIError(429, {"message": "quota exceeded"}),
            APIError(503, {"message": "service unavailable"}),
        ]

        with self.assertLogs("assistant.services", level="WARNING") as captured:
            response = self.client.post(
                "/api/v1/assistant/chat",
                data={"message": "Sugiere una cena."},
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("temporalmente saturado", response.json()["error"]["message"])
        self.assertEqual(
            [record.levelname for record in captured.records],
            ["WARNING", "WARNING", "ERROR"],
        )
        self.assertIsNotNone(captured.records[-1].exc_info)

    @override_settings(GEMINI_API_KEY="clave-de-prueba")
    @patch("assistant.services.genai.Client")
    def test_provider_failure_does_not_create_partial_conversation(self, client_factory):
        client_factory.return_value.models.generate_content.side_effect = APIError(
            500, {"message": "provider failure"}
        )

        response = self.client.post(
            "/api/v1/assistant/chat",
            data={"message": "¿Cómo organizo mi rutina?"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("no está disponible", response.json()["error"]["message"])
        self.assertEqual(Conversation.objects.count(), 0)

    def test_incomplete_profile_and_client_context_do_not_drive_answers(self):
        profile = self.owner.profile
        profile.is_complete = False
        profile.save(update_fields=["is_complete"])

        response = self.client.post(
            "/api/v1/assistant/chat",
            data={
                "message": "Sugiere una comida.",
                "context": {"alergias_restricciones": "ninguna"},
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 409)
        self.assertIn("Completa tu perfil", response.json()["error"]["message"])
        self.assertEqual(Conversation.objects.count(), 0)

    @override_settings(GEMINI_API_KEY="clave-de-prueba")
    @patch("assistant.services.genai.Client")
    def test_conversation_history_is_owner_scoped(self, client_factory):
        client_factory.return_value.models.generate_content.return_value.text = "Respuesta segura."
        conversation = Conversation.objects.create(owner=self.owner)
        AssistantMessage.objects.create(
            conversation=conversation,
            role=AssistantMessage.Role.USER,
            content="Contexto anterior.",
        )

        response = self.client.post(
            "/api/v1/assistant/chat",
            data={
                "message": "Continúa.",
                "conversation_id": conversation.id,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        prompt = client_factory.return_value.models.generate_content.call_args.kwargs["contents"]
        self.assertIn("Contexto anterior.", prompt)

        own_history = self.client.get(
            f"/api/v1/assistant/conversations/{conversation.id}"
        )
        self.assertEqual(own_history.status_code, 200, own_history.content)
        self.assertEqual(len(own_history.json()["messages"]), 3)
        self.assertEqual(
            self.client.delete(
                f"/api/v1/assistant/conversations/{conversation.id}"
            ).status_code,
            200,
        )
        conversation = Conversation.objects.create(owner=self.owner)

        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(self.other_owner).access_token}"
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/assistant/conversations/{conversation.id}"
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/v1/assistant/conversations/{conversation.id}"
            ).status_code,
            404,
        )
        self.assertTrue(Conversation.objects.filter(pk=conversation.id).exists())
