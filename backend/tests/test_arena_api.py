import re

from django.db import IntegrityError, transaction
from django.test import TestCase
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from arena.models import Friendship, InAppNotification, WarriorProfile


class ArenaApiTests(TestCase):
    def setUp(self):
        self.owner = self._create_user("arena-owner@example.com", "Guerrera Uno")
        self.friend = self._create_user("arena-friend@example.com", "Guerrero Dos")
        self.other = self._create_user("arena-other@example.com", "Guerrero Tres")
        self._authenticate(self.owner)

    def _create_user(self, email, full_name):
        user = Account.objects.create_user(email=email, password="ClaveSegura123!")
        Profile.objects.create(user=user, full_name=full_name)
        return user

    def _authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def _warrior(self, user):
        self._authenticate(user)
        response = self.client.get("/api/v1/arena/warrior/me")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def _send_request(self, user, code):
        self._authenticate(user)
        return self.client.post(
            "/api/v1/arena/friends/request",
            data={"friend_code": code},
            content_type="application/json",
        )

    def test_warrior_profile_is_lazy_unique_and_has_deterministic_levels(self):
        warrior = self._warrior(self.owner)
        second = self._warrior(self.friend)

        self.assertRegex(warrior["friend_code"], re.compile(r"^RF-[A-HJ-NP-Z2-9]{5}$"))
        self.assertNotEqual(warrior["friend_code"], second["friend_code"])
        self.assertEqual(warrior["display_name"], "Guerrera Uno")
        self.assertEqual(warrior["civilization"], "ROME")
        self.assertEqual(warrior["archetype"], "GLADIATOR")
        self.assertEqual(warrior["level"], 1)
        self.assertEqual(warrior["rank_title"], "Iniciado")

        legacy_user = Account.objects.create_user(
            email="legacy-warrior@example.com",
            password="ClaveSegura123!",
        )
        legacy_warrior = self._warrior(legacy_user)
        self.assertEqual(legacy_warrior["display_name"], "legacy-warrior")
        self.assertNotEqual(warrior["friend_code"], legacy_warrior["friend_code"])

        profile = WarriorProfile.objects.get(user=self.owner)
        profile.xp = 1000
        profile.save(update_fields=["xp"])
        self.assertEqual(profile.level, 2)
        self.assertEqual(profile.rank_title, "Legionario")

    def test_patch_validates_civilization_archetype_and_defaults_new_civilization(self):
        self._warrior(self.owner)
        valid = self.client.patch(
            "/api/v1/arena/warrior/me",
            data={
                "civilization": "GREECE",
                "archetype": "ATHENA",
                "display_name": "Atenea",
                "battle_motto": "Estrategia antes que fuerza",
            },
            content_type="application/json",
        )
        self.assertEqual(valid.status_code, 200, valid.content)
        self.assertEqual(valid.json()["civilization"], "GREECE")
        self.assertEqual(valid.json()["archetype"], "ATHENA")
        self.assertEqual(valid.json()["display_name"], "Atenea")

        changed_civilization = self.client.patch(
            "/api/v1/arena/warrior/me",
            data={"civilization": "EGYPT"},
            content_type="application/json",
        )
        self.assertEqual(changed_civilization.status_code, 200)
        self.assertEqual(changed_civilization.json()["archetype"], "PHARAOH")

        invalid = self.client.patch(
            "/api/v1/arena/warrior/me",
            data={"civilization": "ROME", "archetype": "ANUBIS"},
            content_type="application/json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.json()["error"]["code"], "arquetipo_invalido")

    def test_new_civilizations_and_archetypes_are_available_and_validated(self):
        catalog = self._warrior(self.owner)["civilization_options"]
        self.assertEqual(
            {item["value"] for item in catalog},
            {"ROME", "GREECE", "EGYPT", "INCA", "AZTEC", "NORSE"},
        )
        selections = (
            ("INCA", "AUCA_RUNA"),
            ("AZTEC", "JAGUAR_WARRIOR"),
            ("NORSE", "VALKYRIE"),
        )
        for civilization, archetype in selections:
            response = self.client.patch(
                "/api/v1/arena/warrior/me",
                data={"civilization": civilization, "archetype": archetype},
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200, response.content)
            self.assertEqual(response.json()["civilization"], civilization)
            self.assertEqual(response.json()["archetype"], archetype)

        invalid_pair = self.client.patch(
            "/api/v1/arena/warrior/me",
            data={"civilization": "INCA", "archetype": "GLADIATOR"},
            content_type="application/json",
        )
        self.assertEqual(invalid_pair.status_code, 400)
        self.assertEqual(
            invalid_pair.json()["error"]["code"],
            "arquetipo_invalido",
        )

    def test_request_by_code_sends_notification_and_duplicate_or_own_codes_fail(self):
        owner_code = self._warrior(self.owner)["friend_code"]
        friend_code = self._warrior(self.friend)["friend_code"]

        own_request = self._send_request(self.owner, owner_code.lower())
        self.assertEqual(own_request.status_code, 400)
        self.assertEqual(own_request.json()["error"]["code"], "codigo_propio")

        invalid_code = self._send_request(self.owner, "RF-XXXXX")
        self.assertEqual(invalid_code.status_code, 404)

        created = self._send_request(self.owner, f" {friend_code.lower()} ")
        self.assertEqual(created.status_code, 201, created.content)
        friendship_id = created.json()["friendship"]["id"]
        self.assertEqual(
            InAppNotification.objects.filter(
                recipient=self.friend,
                kind=InAppNotification.Kind.FRIEND_REQUEST,
            ).count(),
            1,
        )

        duplicate = self._send_request(self.owner, friend_code)
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.json()["error"]["code"], "solicitud_pendiente")
        self.assertEqual(Friendship.objects.filter(pair_key__isnull=False).count(), 1)
        self.assertEqual(friendship_id, Friendship.objects.get().id)

    def test_friend_request_can_be_accepted_declined_cancelled_and_removed(self):
        friend_code = self._warrior(self.friend)["friend_code"]
        sent = self._send_request(self.owner, friend_code)
        friendship_id = sent.json()["friendship"]["id"]

        self._authenticate(self.owner)
        forbidden = self.client.post(
            f"/api/v1/arena/friends/{friendship_id}/accept"
        )
        self.assertEqual(forbidden.status_code, 404)

        self._authenticate(self.friend)
        accepted = self.client.post(
            f"/api/v1/arena/friends/{friendship_id}/accept"
        )
        self.assertEqual(accepted.status_code, 200, accepted.content)
        self.assertEqual(
            InAppNotification.objects.filter(
                recipient=self.owner,
                kind=InAppNotification.Kind.FRIEND_ACCEPTED,
            ).count(),
            1,
        )
        friends = self.client.get("/api/v1/arena/friends").json()["friends"]
        self.assertEqual(len(friends), 1)
        self.assertEqual(friends[0]["warrior_profile"]["display_name"], "Guerrera Uno")
        self.assertIn("active_streak_days", friends[0]["warrior_profile"])

        removed = self.client.delete(f"/api/v1/arena/friends/{friendship_id}")
        self.assertEqual(removed.status_code, 200)
        self.assertFalse(Friendship.objects.filter(pk=friendship_id).exists())

        another_request = self._send_request(self.owner, friend_code)
        another_id = another_request.json()["friendship"]["id"]
        self._authenticate(self.owner)
        cancelled = self.client.post(
            f"/api/v1/arena/friends/{another_id}/decline"
        )
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(
            Friendship.objects.get(pk=another_id).status,
            Friendship.Status.DECLINED,
        )
        resent = self._send_request(self.owner, friend_code)
        self.assertEqual(resent.status_code, 201)
        self.assertEqual(resent.json()["friendship"]["id"], another_id)

    def test_crossed_pending_request_is_auto_accepted_and_notifies_both(self):
        owner_code = self._warrior(self.owner)["friend_code"]
        friend_code = self._warrior(self.friend)["friend_code"]
        first = self._send_request(self.friend, owner_code)
        self.assertEqual(first.status_code, 201)
        friendship_id = first.json()["friendship"]["id"]

        crossed = self._send_request(self.owner, friend_code)

        self.assertEqual(crossed.status_code, 200, crossed.content)
        self.assertEqual(crossed.json()["result"], "accepted")
        friendship = Friendship.objects.get(pk=friendship_id)
        self.assertEqual(friendship.status, Friendship.Status.ACCEPTED)
        self.assertEqual(
            InAppNotification.objects.filter(
                recipient__in=[self.owner, self.friend],
                kind=InAppNotification.Kind.FRIEND_ACCEPTED,
            ).count(),
            2,
        )

    def test_friendship_database_constraints_block_self_and_reverse_duplicates(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Friendship.objects.create(
                    requester=self.owner,
                    addressee=self.owner,
                )

        Friendship.objects.create(
            requester=self.owner,
            addressee=self.friend,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Friendship.objects.create(
                    requester=self.friend,
                    addressee=self.owner,
                )

    def test_notifications_are_limited_owned_and_markable(self):
        notifications = [
            InAppNotification(
                recipient=self.owner,
                kind=InAppNotification.Kind.ARENA_NUDGE,
                title=f"Aviso {index}",
                body="Continúa con tu reto.",
            )
            for index in range(31)
        ]
        InAppNotification.objects.bulk_create(notifications)
        private_notification = InAppNotification.objects.create(
            recipient=self.other,
            kind=InAppNotification.Kind.ARENA_STARTED,
            title="Privada",
            body="Solo para otro usuario.",
        )
        self._authenticate(self.owner)

        response = self.client.get("/api/v1/arena/notifications")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["unread_count"], 31)
        self.assertEqual(len(response.json()["items"]), 30)

        notification_id = response.json()["items"][0]["id"]
        marked = self.client.post(
            f"/api/v1/arena/notifications/{notification_id}/read"
        )
        self.assertEqual(marked.status_code, 200)
        self.assertEqual(
            self.client.get("/api/v1/arena/notifications").json()["unread_count"],
            30,
        )
        self.assertEqual(
            self.client.post(
                f"/api/v1/arena/notifications/{private_notification.id}/read"
            ).status_code,
            404,
        )

        read_all = self.client.post("/api/v1/arena/notifications/read-all")
        self.assertEqual(read_all.status_code, 200)
        self.assertEqual(
            self.client.get("/api/v1/arena/notifications").json()["unread_count"],
            0,
        )
        self._authenticate(self.other)
        self.assertEqual(
            self.client.get("/api/v1/arena/notifications").json()["unread_count"],
            1,
        )
