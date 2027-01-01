import base64
import json
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from ninja_jwt.tokens import RefreshToken
from py_vapid import Vapid

from accounts.models import Account, Profile
from arena.models import (
    InAppNotification,
    PushPreference,
    PushSubscription,
)
from arena.services import _create_notification


class ArenaPushTests(TestCase):
    def setUp(self):
        self.owner = self._create_user("push-owner@example.com", "Guerrera Uno")
        self.other = self._create_user("push-other@example.com", "Guerrero Dos")
        self._authenticate(self.owner)
        self.endpoint = "https://fcm.googleapis.com/fcm/send/test-subscription"
        self.subscription_payload = {
            "endpoint": self.endpoint,
            "keys": {
                "p256dh": self._encoded_key(65),
                "auth": self._encoded_key(16),
            },
            "user_agent": "Test Browser",
        }

    def _create_user(self, email, full_name):
        user = Account.objects.create_user(email=email, password="ClaveSegura123!")
        Profile.objects.create(user=user, full_name=full_name)
        return user

    def _authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    @staticmethod
    def _encoded_key(length):
        return base64.urlsafe_b64encode(bytes([4]) * length).decode("ascii").rstrip("=")

    @override_settings(
        VAPID_PUBLIC_KEY="public-test-key",
        VAPID_PRIVATE_KEY="private-test-key",
        VAPID_SUBJECT="mailto:test@example.com",
    )
    def test_subscriptions_are_owned_by_the_authenticated_user(self):
        created = self.client.post(
            "/api/v1/arena/push/subscribe",
            data=self.subscription_payload,
            content_type="application/json",
        )
        self.assertEqual(created.status_code, 200, created.content)
        self.assertEqual(PushSubscription.objects.get().user, self.owner)

        self._authenticate(self.other)
        status = self.client.get("/api/v1/arena/push/status")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json()["subscription_count"], 0)
        self.assertNotIn("private_key", status.json())

        foreign_unsubscribe = self.client.post(
            "/api/v1/arena/push/unsubscribe",
            data={"endpoint": self.endpoint},
            content_type="application/json",
        )
        self.assertEqual(foreign_unsubscribe.status_code, 200)
        self.assertEqual(foreign_unsubscribe.json()["removed"], 0)
        self.assertTrue(PushSubscription.objects.filter(user=self.owner).exists())

        duplicate = self.client.post(
            "/api/v1/arena/push/subscribe",
            data=self.subscription_payload,
            content_type="application/json",
        )
        self.assertEqual(duplicate.status_code, 409)

    @override_settings(
        VAPID_PUBLIC_KEY="public-test-key",
        VAPID_PRIVATE_KEY="private-test-key",
        VAPID_SUBJECT="mailto:test@example.com",
    )
    def test_preferences_are_saved_and_subscription_endpoint_is_validated(self):
        patch_response = self.client.patch(
            "/api/v1/arena/push/preferences",
            data={"enabled": False, "arena_activity": False},
            content_type="application/json",
        )
        self.assertEqual(patch_response.status_code, 200, patch_response.content)
        self.assertFalse(patch_response.json()["preferences"]["enabled"])
        self.assertFalse(patch_response.json()["preferences"]["arena_activity"])
        self.assertEqual(PushPreference.objects.get(user=self.owner).battle_invites, True)

        invalid = self.client.post(
            "/api/v1/arena/push/subscribe",
            data={
                **self.subscription_payload,
                "endpoint": "https://127.0.0.1/push",
            },
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.json()["error"]["code"], "push_endpoint_invalid")

    @override_settings(
        VAPID_PUBLIC_KEY="public-test-key",
        VAPID_PRIVATE_KEY="private-test-key",
        VAPID_SUBJECT="mailto:test@example.com",
    )
    @patch("arena.push.webpush")
    def test_notifications_dispatch_push_after_commit_with_same_origin_deep_link(
        self, send_push
    ):
        PushSubscription.objects.create(
            user=self.owner,
            endpoint=self.endpoint,
            p256dh=self.subscription_payload["keys"]["p256dh"],
            auth=self.subscription_payload["keys"]["auth"],
        )
        with self.captureOnCommitCallbacks(execute=True):
            notification = _create_notification(
                self.owner,
                self.other,
                InAppNotification.Kind.ARENA_NUDGE,
                "Sigue avanzando",
                "Tu escuadrón te anima.",
                {"arena_id": 321},
            )

        self.assertTrue(InAppNotification.objects.filter(pk=notification.pk).exists())
        send_push.assert_called_once()
        self.assertEqual(
            json.loads(send_push.call_args.kwargs["data"])["url"],
            "/arena?arenaId=321",
        )
        self.assertEqual(send_push.call_args.kwargs["timeout"], 5)

    @override_settings(
        VAPID_PUBLIC_KEY="public-test-key",
        VAPID_PRIVATE_KEY="private-test-key",
        VAPID_SUBJECT="mailto:test@example.com",
    )
    @patch("arena.push.webpush", side_effect=RuntimeError("push transport offline"))
    def test_push_transport_failure_does_not_undo_in_app_notification(self, _send_push):
        PushSubscription.objects.create(
            user=self.owner,
            endpoint=self.endpoint,
            p256dh=self.subscription_payload["keys"]["p256dh"],
            auth=self.subscription_payload["keys"]["auth"],
        )
        with self.captureOnCommitCallbacks(execute=True):
            notification = _create_notification(
                self.owner,
                self.other,
                InAppNotification.Kind.FRIEND_REQUEST,
                "Nueva solicitud",
                "Tienes una solicitud.",
                {"friendship_id": 10},
            )
        self.assertTrue(InAppNotification.objects.filter(pk=notification.pk).exists())
        _send_push.assert_called_once()

    @override_settings(
        VAPID_PUBLIC_KEY="public-test-key",
        VAPID_PRIVATE_KEY="private-test-key",
        VAPID_SUBJECT="mailto:test@example.com",
    )
    @patch("arena.push.webpush")
    def test_test_push_endpoint_sends_only_to_the_authenticated_user(self, send_push):
        PushSubscription.objects.create(
            user=self.owner,
            endpoint=self.endpoint,
            p256dh=self.subscription_payload["keys"]["p256dh"],
            auth=self.subscription_payload["keys"]["auth"],
        )
        response = self.client.post("/api/v1/arena/push/test")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["sent"], 1)
        send_push.assert_called_once()
        self.assertEqual(send_push.call_args.kwargs["subscription_info"]["endpoint"], self.endpoint)

    @override_settings(
        VAPID_PUBLIC_KEY="public-test-key",
        VAPID_PRIVATE_KEY="private-test-key",
        VAPID_SUBJECT="mailto:test@example.com",
    )
    @patch("arena.push.webpush")
    def test_event_preferences_suppress_only_the_selected_push_category(self, send_push):
        PushSubscription.objects.create(
            user=self.owner,
            endpoint=self.endpoint,
            p256dh=self.subscription_payload["keys"]["p256dh"],
            auth=self.subscription_payload["keys"]["auth"],
        )
        PushPreference.objects.create(
            user=self.owner,
            enabled=True,
            friend_requests=True,
            battle_invites=True,
            arena_activity=False,
        )
        with self.captureOnCommitCallbacks(execute=True):
            _create_notification(
                self.owner,
                self.other,
                InAppNotification.Kind.ARENA_NUDGE,
                "Sigue avanzando",
                "Tu escuadrón te anima.",
                {"arena_id": 321},
            )
        send_push.assert_not_called()

        with self.captureOnCommitCallbacks(execute=True):
            _create_notification(
                self.owner,
                self.other,
                InAppNotification.Kind.FRIEND_REQUEST,
                "Nueva solicitud",
                "Tienes una solicitud.",
                {"friendship_id": 10},
            )
        send_push.assert_called_once()
        self.assertEqual(
            json.loads(send_push.call_args.kwargs["data"])["url"],
            "/arena?tab=friends",
        )
        send_push.assert_called_once()

    def test_key_generation_command_outputs_compatible_keys_without_writing_files(self):
        output = StringIO()
        call_command("generate_vapid_keys", stdout=output)
        values = dict(
            line.split("=", 1)
            for line in output.getvalue().splitlines()
            if line.startswith("VAPID_") and "=" in line
        )
        self.assertEqual(set(values), {"VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUBJECT"})
        self.assertEqual(len(base64.urlsafe_b64decode(
            values["VAPID_PUBLIC_KEY"] + "=" * (-len(values["VAPID_PUBLIC_KEY"]) % 4)
        )), 65)
        self.assertIsNotNone(Vapid.from_string(values["VAPID_PRIVATE_KEY"]).private_key)
