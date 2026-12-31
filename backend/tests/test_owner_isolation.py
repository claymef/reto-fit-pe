from datetime import date

from django.test import TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from assistant.models import ChatSession
from progress.models import WeighIn


class OwnerIsolationTests(TestCase):
    def test_another_account_cannot_read_or_delete_private_progress_or_chat(self):
        owner = Account.objects.create_user(
            email="dueño@example.com", password="ClaveSegura123!"
        )
        other_owner = Account.objects.create_user(
            email="visita@example.com", password="ClaveSegura123!"
        )
        Profile.objects.create(user=owner, full_name="Perfil privado")
        weigh_in = WeighIn.objects.create(
            owner=owner, measurement_date=date(2026, 3, 10), weight_kg=75
        )
        session = ChatSession.objects.create(user=owner, title="Conversación privada")
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(other_owner).access_token}"
        )

        self.assertEqual(self.client.get("/api/v1/weigh-ins").json()["results"], [])
        self.assertEqual(
            self.client.delete(f"/api/v1/weigh-ins/{weigh_in.id}").status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/assistant/sessions/{session.id}/messages"
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(
                f"/api/v1/assistant/sessions/{session.id}"
            ).status_code,
            404,
        )
        self.assertTrue(WeighIn.objects.filter(pk=weigh_in.id).exists())
        self.assertTrue(ChatSession.objects.filter(pk=session.id).exists())
