from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from arena.models import (
    ArenaParticipant,
    BattleArena,
    Friendship,
    WarriorMedal,
    WarriorProfile,
)
from arena.services import MEDAL_CATALOG, evaluate_and_grant_medals


class ArenaMedalTests(TestCase):
    def setUp(self):
        self.owner = self._create_user("medal-owner@example.com", "Guerrera Uno")
        self.friend = self._create_user("medal-friend@example.com", "Guerrero Dos")

    def _create_user(self, email, full_name):
        user = Account.objects.create_user(email=email, password="ClaveSegura123!")
        Profile.objects.create(user=user, full_name=full_name)
        return user

    def _authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def _completed_arena(
        self,
        user,
        *,
        mode=BattleArena.Mode.DUEL_1V1,
        metric=BattleArena.Metric.ACTIVE_KCAL,
        score=100,
        winner=True,
        duration_days=7,
        boss="",
    ):
        today = timezone.localdate()
        arena = BattleArena.objects.create(
            title=f"Prueba {mode} {metric} {score}",
            creator=user,
            mode=mode,
            metric=metric,
            status=BattleArena.Status.COMPLETED,
            duration_days=duration_days,
            starts_at=today - timedelta(days=duration_days - 1),
            ends_at=today,
            boss_archetype=boss or None,
            boss_target_points=100 if boss else 0,
            rewards_granted=True,
        )
        participant = ArenaParticipant.objects.create(
            arena=arena,
            user=user,
            status=ArenaParticipant.Status.JOINED,
            score=score,
            is_winner=winner,
            joined_at=timezone.now(),
        )
        return arena, participant

    def test_completed_duel_backfills_medals_idempotently_and_exposes_catalog(self):
        arena, _ = self._completed_arena(self.owner, score=100)
        warrior = WarriorProfile.objects.create(
            user=self.owner,
            friend_code="RF-7K9P2",
            display_name="Guerrera Uno",
            wins_count=1,
        )

        first_grant = evaluate_and_grant_medals(self.owner, arena=arena)
        second_grant = evaluate_and_grant_medals(self.owner, arena=arena)

        codes = set(WarriorMedal.objects.filter(user=self.owner).values_list("code", flat=True))
        self.assertEqual(codes, {"FIRST_BLOOD", "DUELIST_VICTOR"})
        self.assertEqual(len(first_grant), 2)
        self.assertEqual(second_grant, [])

        self._authenticate(self.owner)
        response = self.client.get("/api/v1/arena/warrior/me")
        self.assertEqual(response.status_code, 200, response.content)
        payload = response.json()
        self.assertEqual(payload["medals_summary"], {"unlocked": 2, "total": len(MEDAL_CATALOG)})
        self.assertEqual({medal["code"] for medal in payload["medals"]}, codes)
        self.assertEqual(len(payload["medal_catalog"]), len(MEDAL_CATALOG))
        self.assertIn("civilization_options", payload)
        self.assertEqual(warrior.id, payload["id"])

    def test_medal_catalog_grants_boss_titan_precision_consistency_and_triple_crown(self):
        warrior = WarriorProfile.objects.create(
            user=self.owner,
            friend_code="RF-4D6F8",
            display_name="Guerrera Uno",
            wins_count=3,
        )
        self._completed_arena(
            self.owner,
            mode=BattleArena.Mode.COOP_BOSS,
            metric=BattleArena.Metric.ACTIVE_KCAL,
            score=2501,
            boss=BattleArena.BossArchetype.COLOSSUS,
        )
        self._completed_arena(
            self.owner,
            mode=BattleArena.Mode.COLISEUM_GROUP,
            metric=BattleArena.Metric.CALORIE_PRECISION,
            score=500,
            winner=False,
        )
        self._completed_arena(
            self.owner,
            mode=BattleArena.Mode.COLISEUM_GROUP,
            metric=BattleArena.Metric.CONSISTENCY_DAYS,
            score=700,
            winner=False,
        )

        evaluate_and_grant_medals(self.owner)
        codes = set(WarriorMedal.objects.filter(user=self.owner).values_list("code", flat=True))
        self.assertEqual(
            codes,
            {
                "FIRST_BLOOD",
                "BEAST_SLAYER",
                "TITAN_OUTPUT",
                "IRON_PRECISION",
                "RELENTLESS_CONSISTENCY",
                "TRIPLE_CROWN",
            },
        )
        self.assertTrue(
            WarriorMedal.objects.filter(
                user=self.owner,
                code="TITAN_OUTPUT",
                arena__metric=BattleArena.Metric.ACTIVE_KCAL,
            ).exists()
        )
        warrior.refresh_from_db()
        self.assertEqual(warrior.wins_count, 3)

    def test_friends_and_battle_participants_include_featured_medals(self):
        arena, _ = self._completed_arena(self.owner)
        evaluate_and_grant_medals(self.owner, arena=arena)
        friend_arena, _ = self._completed_arena(self.friend)
        evaluate_and_grant_medals(self.friend, arena=friend_arena)
        Friendship.objects.create(
            requester=self.owner,
            addressee=self.friend,
            status=Friendship.Status.ACCEPTED,
        )
        ArenaParticipant.objects.create(
            arena=arena,
            user=self.friend,
            status=ArenaParticipant.Status.JOINED,
            score=50,
            joined_at=timezone.now(),
        )

        self._authenticate(self.owner)
        friends = self.client.get("/api/v1/arena/friends").json()["friends"]
        self.assertEqual(
            {medal["code"] for medal in friends[0]["warrior_profile"]["featured_medals"]},
            {"FIRST_BLOOD", "DUELIST_VICTOR"},
        )

        battle = self.client.get(f"/api/v1/arena/battles/{arena.id}")
        self.assertEqual(battle.status_code, 200, battle.content)
        owner_payload = next(
            item for item in battle.json()["participants"] if item["warrior_profile"]["display_name"] == "Guerrera Uno"
        )
        self.assertEqual(
            {medal["code"] for medal in owner_payload["warrior_profile"]["featured_medals"]},
            {"FIRST_BLOOD", "DUELIST_VICTOR"},
        )
