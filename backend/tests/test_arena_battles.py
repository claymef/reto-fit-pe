from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count
from django.test import TestCase
from django.utils import timezone
from ninja_jwt.tokens import RefreshToken

from accounts.models import Account, Profile
from arena.models import (
    ArenaEvent,
    ArenaParticipant,
    BattleArena,
    Friendship,
    InAppNotification,
    WarriorMedal,
    WarriorProfile,
)
from arena.services import (
    GOD_UNLOCK_THRESHOLD,
    evaluate_and_grant_medals,
    suggested_boss_target_points,
    sync_arena_scores,
)
from nutrition.models import FoodReference, Meal, MealItem
from training.models import ExerciseSession


class ArenaBattleTests(TestCase):
    def setUp(self):
        self.owner = self._create_user("battle-owner@example.com", "Creadora")
        self.friend = self._create_user("battle-friend@example.com", "Rival")
        self.other = self._create_user("battle-other@example.com", "Ajeno")
        self.friendship = Friendship.objects.create(
            requester=self.owner,
            addressee=self.friend,
            status=Friendship.Status.ACCEPTED,
        )
        self.food = FoodReference.objects.create(
            code="TEST-ARENA-FOOD",
            name="Alimento de prueba para Arena",
            group_code="A",
            group_name="Prueba",
            calories_kcal=100,
            protein_g=5,
            carbs_g=10,
            fat_g=2,
            source_citation="Fixture de pruebas",
        )
        self._authenticate(self.owner)

    def _create_user(self, email, full_name):
        user = Account.objects.create(email=email)
        user.set_unusable_password()
        user.save(update_fields=["password"])
        Profile.objects.create(
            user=user,
            full_name=full_name,
            daily_calorie_goal_kcal=2000,
            current_weight_kg=75,
            bmr_kcal=1500,
            base_tdee_kcal=2000,
            is_complete=True,
        )
        return user

    def _authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def _post_battle(self, **overrides):
        payload = {
            "title": "Reto de prueba",
            "mode": "DUEL_1V1",
            "metric": "ACTIVE_KCAL",
            "duration_days": 7,
            "friendship_ids": [self.friendship.id],
        }
        payload.update(overrides)
        return self.client.post(
            "/api/v1/arena/battles",
            data=payload,
            content_type="application/json",
        )

    def _create_active_arena(
        self,
        metric,
        *,
        mode=BattleArena.Mode.COLISEUM_GROUP,
        ends_at=None,
        boss_target_points=0,
    ):
        today = timezone.localdate()
        starts_at = today - timedelta(days=3)
        arena = BattleArena.objects.create(
            title="Arena de prueba",
            creator=self.owner,
            mode=mode,
            metric=metric,
            status=BattleArena.Status.ACTIVE,
            duration_days=7,
            starts_at=starts_at,
            ends_at=ends_at or today,
            boss_archetype=(
                BattleArena.BossArchetype.COLOSSUS
                if mode == BattleArena.Mode.COOP_BOSS
                else None
            ),
            boss_target_points=boss_target_points,
        )
        joined_at = timezone.make_aware(datetime.combine(starts_at, time.min))
        for user in (self.owner, self.friend):
            ArenaParticipant.objects.create(
                arena=arena,
                user=user,
                status=ArenaParticipant.Status.JOINED,
                joined_at=joined_at,
            )
        return arena

    def _exercise(
        self,
        user,
        activity_date,
        kcal,
        minutes=30,
    ):
        return ExerciseSession.objects.create(
            owner=user,
            date=activity_date,
            kind=ExerciseSession.Kind.CARDIO,
            duration_minutes=minutes,
            estimated_kcal=kcal,
        )

    def _meal(self, user, activity_date, kcal):
        meal = Meal.objects.create(
            owner=user,
            date=activity_date,
            category=Meal.Category.BREAKFAST,
        )
        return MealItem.objects.create(
            meal=meal,
            food=self.food,
            grams=100,
            kcal_total=kcal,
            protein_total_g=5,
            carbohydrate_total_g=10,
            fat_total_g=2,
        )

    def _create_squad_friend(self, index):
        user = self._create_user(
            f"squad-friend-{index}@example.com",
            f"Guerrero Escuadrón {index}",
        )
        Friendship.objects.create(
            requester=self.owner,
            addressee=user,
            status=Friendship.Status.ACCEPTED,
        )
        return user

    def _post_squad_war(self, team_a_friend_ids=None, team_b_friend_ids=None, **overrides):
        payload = {
            "title": "Guerra de prueba",
            "mode": BattleArena.Mode.SQUAD_WAR,
            "metric": BattleArena.Metric.ACTIVE_KCAL,
            "duration_days": 7,
            "team_a_friend_ids": team_a_friend_ids or [],
            "team_b_friend_ids": team_b_friend_ids or [],
        }
        payload.update(overrides)
        return self.client.post(
            "/api/v1/arena/battles",
            data=payload,
            content_type="application/json",
        )

    def _accept_squad_invites(self, arena, users):
        for user in users:
            self._authenticate(user)
            response = self.client.post(
                f"/api/v1/arena/battles/{arena.id}/accept"
            )
            self.assertEqual(response.status_code, 200, response.content)
        self._authenticate(self.owner)

    def _set_squad_dates(self, arena, ends_at):
        arena.starts_at = ends_at - timedelta(days=arena.duration_days - 1)
        arena.ends_at = ends_at
        arena.save(update_fields=["starts_at", "ends_at", "updated_at"])
        joined_at = timezone.make_aware(
            datetime.combine(arena.starts_at, time.min)
        )
        ArenaParticipant.objects.filter(
            arena=arena,
            status=ArenaParticipant.Status.JOINED,
        ).update(joined_at=joined_at)

    def test_duel_stays_pending_until_acceptance_then_starts_and_notifies(self):
        created = self._post_battle()
        self.assertEqual(created.status_code, 201, created.content)
        arena_id = created.json()["id"]
        arena = BattleArena.objects.get(pk=arena_id)
        self.assertEqual(arena.status, BattleArena.Status.PENDING)
        self.assertIsNone(arena.starts_at)
        self.assertEqual(
            InAppNotification.objects.filter(
                recipient=self.friend,
                kind=InAppNotification.Kind.CHALLENGE_INVITE,
                payload__arena_id=arena.id,
            ).count(),
            1,
        )
        creator_lists = self.client.get("/api/v1/arena/battles").json()
        self.assertIn(arena.id, [item["id"] for item in creator_lists["active"]])

        self._authenticate(self.friend)
        invitation_lists = self.client.get("/api/v1/arena/battles").json()
        self.assertIn(arena.id, [item["id"] for item in invitation_lists["invitations"]])
        accepted = self.client.post(f"/api/v1/arena/battles/{arena.id}/accept")
        self.assertEqual(accepted.status_code, 200, accepted.content)
        arena.refresh_from_db()
        self.assertEqual(arena.status, BattleArena.Status.ACTIVE)
        self.assertEqual(arena.starts_at, timezone.localdate())
        self.assertEqual(
            arena.ends_at,
            timezone.localdate() + timedelta(days=arena.duration_days - 1),
        )
        self.assertEqual(
            InAppNotification.objects.filter(
                recipient__in=[self.owner, self.friend],
                kind=InAppNotification.Kind.ARENA_STARTED,
            ).count(),
            2,
        )
        self.assertTrue(
            ArenaEvent.objects.filter(
                arena=arena, kind=ArenaEvent.Kind.ARENA_STARTED
            ).exists()
        )
        joined_lists = self.client.get("/api/v1/arena/battles").json()
        self.assertIn(arena.id, [item["id"] for item in joined_lists["active"]])

        self._authenticate(self.owner)
        cannot_cancel = self.client.post(f"/api/v1/arena/battles/{arena.id}/cancel")
        self.assertEqual(cannot_cancel.status_code, 409)

    def test_group_and_coop_start_immediately_with_suggested_boss_target(self):
        group = self._post_battle(
            mode=BattleArena.Mode.COLISEUM_GROUP,
            metric=BattleArena.Metric.WORKOUT_MINUTES,
        )
        self.assertEqual(group.status_code, 201, group.content)
        group_arena = BattleArena.objects.get(pk=group.json()["id"])
        self.assertEqual(group_arena.status, BattleArena.Status.ACTIVE)
        self.assertEqual(group_arena.starts_at, timezone.localdate())
        self.assertEqual(group_arena.ends_at, timezone.localdate() + timedelta(days=6))

        coop = self._post_battle(
            title="Jefe cooperativo",
            mode=BattleArena.Mode.COOP_BOSS,
            metric=BattleArena.Metric.CONSISTENCY_DAYS,
            duration_days=3,
            boss_archetype="SPHINX",
            boss_target_points=0,
        )
        self.assertEqual(coop.status_code, 201, coop.content)
        boss_arena = BattleArena.objects.get(pk=coop.json()["id"])
        self.assertEqual(boss_arena.status, BattleArena.Status.ACTIVE)
        self.assertEqual(boss_arena.boss_target_points, 561)
        self.assertEqual(boss_arena.difficulty, BattleArena.Difficulty.WARRIOR)
        self.assertEqual(boss_arena.boss_tier, BattleArena.BossTier.BEAST)
        self.assertEqual(
            boss_arena.participants.get(user=self.friend).status,
            ArenaParticipant.Status.INVITED,
        )
        self.assertTrue(
            ArenaEvent.objects.filter(
                arena=boss_arena, kind=ArenaEvent.Kind.ARENA_STARTED
            ).exists()
        )
        self._authenticate(self.friend)
        accepted = self.client.post(f"/api/v1/arena/battles/{boss_arena.id}/accept")
        self.assertEqual(accepted.status_code, 200, accepted.content)
        joined_participant = boss_arena.participants.get(user=self.friend)
        self.assertEqual(joined_participant.status, ArenaParticipant.Status.JOINED)
        self.assertIsNotNone(joined_participant.joined_at)
        self.assertTrue(
            ArenaEvent.objects.filter(
                arena=boss_arena, kind=ArenaEvent.Kind.PLAYER_JOINED
            ).exists()
        )

        self._authenticate(self.owner)
        cancelled = self.client.post(
            f"/api/v1/arena/battles/{group_arena.id}/cancel"
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        group_arena.refresh_from_db()
        self.assertEqual(group_arena.status, BattleArena.Status.CANCELLED)

    def test_pending_invitation_can_be_declined_and_creator_can_cancel_duel(self):
        created = self._post_battle()
        arena_id = created.json()["id"]
        self._authenticate(self.friend)
        declined = self.client.post(f"/api/v1/arena/battles/{arena_id}/decline")
        self.assertEqual(declined.status_code, 200, declined.content)
        self.assertEqual(
            ArenaParticipant.objects.get(arena_id=arena_id, user=self.friend).status,
            ArenaParticipant.Status.DECLINED,
        )

        self._authenticate(self.owner)
        cancelled = self.client.post(f"/api/v1/arena/battles/{arena_id}/cancel")
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        self.assertEqual(
            BattleArena.objects.get(pk=arena_id).status,
            BattleArena.Status.CANCELLED,
        )

    def test_only_accepted_friends_can_be_invited_and_battles_are_private(self):
        pending = Friendship.objects.create(
            requester=self.owner,
            addressee=self.other,
            status=Friendship.Status.PENDING,
        )
        invalid_invitation = self._post_battle(friendship_ids=[pending.id])
        self.assertEqual(invalid_invitation.status_code, 400)
        self.assertEqual(
            invalid_invitation.json()["error"]["code"],
            "amigo_no_aceptado",
        )

        created = self._post_battle()
        arena_id = created.json()["id"]
        self._authenticate(self.other)
        self.assertEqual(
            self.client.get(f"/api/v1/arena/battles/{arena_id}").status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/api/v1/arena/battles/{arena_id}/accept").status_code,
            404,
        )

    def test_active_kcal_and_workout_minutes_use_only_in_range_records(self):
        today = timezone.localdate()
        arena = self._create_active_arena(BattleArena.Metric.ACTIVE_KCAL)
        start = arena.starts_at
        self._exercise(self.owner, start - timedelta(days=1), 900, 90)
        self._exercise(self.owner, start + timedelta(days=1), 120, 25)
        self._exercise(self.owner, today, 230, 40)
        self._exercise(self.owner, today + timedelta(days=1), 800, 80)
        sync_arena_scores(arena)
        owner_participant = arena.participants.get(user=self.owner)
        self.assertEqual(owner_participant.score, 350)

        ExerciseSession.objects.filter(owner=self.owner).delete()
        minutes_arena = self._create_active_arena(
            BattleArena.Metric.WORKOUT_MINUTES
        )
        self._exercise(self.owner, start + timedelta(days=1), 20, Decimal("12.5"))
        self._exercise(self.owner, today, 30, Decimal("30"))
        self._exercise(self.owner, today + timedelta(days=1), 500, 300)
        sync_arena_scores(minutes_arena)
        self.assertEqual(
            minutes_arena.participants.get(user=self.owner).score,
            42.5,
        )

    def test_invited_player_starts_scoring_at_acceptance_time(self):
        arena = self._create_active_arena(BattleArena.Metric.ACTIVE_KCAL)
        participant = arena.participants.get(user=self.owner)
        exercise = self._exercise(self.owner, timezone.localdate(), 125)
        participant.joined_at = exercise.created_at + timedelta(seconds=1)
        participant.save(update_fields=["joined_at"])

        sync_arena_scores(arena)
        participant.refresh_from_db()
        self.assertEqual(participant.score, 0)

        participant.joined_at = exercise.created_at - timedelta(seconds=1)
        participant.save(update_fields=["joined_at"])
        sync_arena_scores(arena)
        participant.refresh_from_db()
        self.assertEqual(participant.score, 125)

    def test_calorie_precision_floor_and_consistency_unique_days(self):
        today = timezone.localdate()
        precision_arena = self._create_active_arena(
            BattleArena.Metric.CALORIE_PRECISION
        )
        self.owner.profile.daily_calorie_goal_kcal = 1250
        self.owner.profile.save(update_fields=["daily_calorie_goal_kcal"])
        start = precision_arena.starts_at
        self._meal(self.owner, start, 1130)
        self._meal(self.owner, start + timedelta(days=1), 1250)
        self._meal(self.owner, start + timedelta(days=2), Decimal("1437.5"))
        self._meal(self.owner, start + timedelta(days=3), 1199)
        self._meal(self.owner, today + timedelta(days=1), 1250)
        sync_arena_scores(precision_arena)
        self.assertEqual(
            precision_arena.participants.get(user=self.owner).score,
            150,
        )

        Meal.objects.filter(owner=self.owner).delete()
        ExerciseSession.objects.filter(owner=self.owner).delete()
        consistency_arena = self._create_active_arena(
            BattleArena.Metric.CONSISTENCY_DAYS
        )
        start = consistency_arena.starts_at
        self._meal(self.owner, start, 1500)
        self._meal(self.owner, start + timedelta(days=1), 1600)
        self._exercise(self.owner, start + timedelta(days=1), 80)
        self._exercise(self.owner, start + timedelta(days=2), 90)
        self._meal(self.owner, today + timedelta(days=1), 1700)
        sync_arena_scores(consistency_arena)
        participant = consistency_arena.participants.get(user=self.owner)
        self.assertEqual(participant.score, 300)
        self.assertEqual(participant.sessions_count, 4)

    def test_overtake_creates_one_event_and_notifies_displaced_leader(self):
        created = self._post_battle()
        arena_id = created.json()["id"]
        self._authenticate(self.friend)
        self.client.post(f"/api/v1/arena/battles/{arena_id}/accept")
        arena = BattleArena.objects.get(pk=arena_id)
        today = timezone.localdate()
        self._exercise(self.friend, today, 100)
        sync_arena_scores(arena)
        self._exercise(self.owner, today, 200)
        sync_arena_scores(arena)
        sync_arena_scores(arena)

        self.assertEqual(
            ArenaEvent.objects.filter(
                arena=arena, kind=ArenaEvent.Kind.OVERTAKE
            ).count(),
            1,
        )
        self.assertEqual(
            ArenaEvent.objects.filter(
                arena=arena, kind=ArenaEvent.Kind.PROGRESS_UPDATE
            ).count(),
            2,
        )
        self.assertEqual(
            InAppNotification.objects.filter(
                recipient=self.friend,
                kind=InAppNotification.Kind.ARENA_OVERTAKE,
            ).count(),
            1,
        )

    def test_nudge_notifies_target_and_returns_cooldown_minutes(self):
        created = self._post_battle()
        arena_id = created.json()["id"]
        self._authenticate(self.friend)
        self.client.post(f"/api/v1/arena/battles/{arena_id}/accept")
        friend_participant = ArenaParticipant.objects.get(
            arena_id=arena_id, user=self.friend
        )
        self._authenticate(self.owner)
        payload = {
            "message": "¡Buen ritmo, guerrero! Sigue así",
            "target_participant_id": friend_participant.id,
        }
        sent = self.client.post(
            f"/api/v1/arena/battles/{arena_id}/nudge",
            data=payload,
            content_type="application/json",
        )
        self.assertEqual(sent.status_code, 201, sent.content)
        self.assertEqual(
            ArenaEvent.objects.filter(
                arena_id=arena_id, kind=ArenaEvent.Kind.NUDGE
            ).count(),
            1,
        )
        self.assertEqual(
            InAppNotification.objects.filter(
                recipient=self.friend,
                kind=InAppNotification.Kind.ARENA_NUDGE,
                payload__arena_id=arena_id,
            ).count(),
            1,
        )
        cooldown = self.client.post(
            f"/api/v1/arena/battles/{arena_id}/nudge",
            data=payload,
            content_type="application/json",
        )
        self.assertEqual(cooldown.status_code, 429)
        self.assertEqual(cooldown.json()["error"]["code"], "nudge_enfriamiento")
        self.assertIn("min.", cooldown.json()["error"]["message"])

    def test_expired_arena_awards_winner_xp_once(self):
        today = timezone.localdate()
        arena = self._create_active_arena(
            BattleArena.Metric.ACTIVE_KCAL,
            mode=BattleArena.Mode.DUEL_1V1,
            ends_at=today - timedelta(days=1),
        )
        activity_date = today - timedelta(days=2)
        self._exercise(self.owner, activity_date, 200)
        self._exercise(self.friend, activity_date, 100)

        sync_arena_scores(arena)
        sync_arena_scores(arena)
        arena.refresh_from_db()
        owner_warrior = WarriorProfile.objects.get(user=self.owner)
        friend_warrior = WarriorProfile.objects.get(user=self.friend)
        self.assertEqual(arena.status, BattleArena.Status.COMPLETED)
        self.assertTrue(arena.rewards_granted)
        self.assertEqual(owner_warrior.xp, 150)
        self.assertEqual(owner_warrior.wins_count, 1)
        self.assertEqual(friend_warrior.xp, 60)
        self.assertEqual(
            set(
                WarriorMedal.objects.filter(user=self.owner).values_list(
                    "code", flat=True
                )
            ),
            {"FIRST_BLOOD", "DUELIST_VICTOR"},
        )
        self.assertEqual(
            ArenaEvent.objects.filter(
                arena=arena, kind=ArenaEvent.Kind.ARENA_FINISHED
            ).count(),
            1,
        )
        self.assertEqual(
            InAppNotification.objects.filter(
                kind=InAppNotification.Kind.ARENA_FINISHED,
                payload__arena_id=arena.id,
            ).count(),
            2,
        )

    def test_coop_boss_defeat_completes_and_rewards_joined_squad(self):
        created = self._post_battle(
            title="Derrota al Coloso",
            mode=BattleArena.Mode.COOP_BOSS,
            boss_archetype="COLOSSUS",
            boss_target_points=100,
        )
        self.assertEqual(created.status_code, 201, created.content)
        arena_id = created.json()["id"]
        self._authenticate(self.friend)
        accepted = self.client.post(f"/api/v1/arena/battles/{arena_id}/accept")
        self.assertEqual(accepted.status_code, 200, accepted.content)

        today = timezone.localdate()
        self._exercise(self.owner, today, 70)
        self._exercise(self.friend, today, 40)
        arena = BattleArena.objects.get(pk=arena_id)
        sync_arena_scores(arena)
        arena.refresh_from_db()

        self.assertEqual(arena.status, BattleArena.Status.COMPLETED)
        self.assertTrue(arena.rewards_granted)
        self.assertEqual(
            ArenaEvent.objects.filter(
                arena=arena, kind=ArenaEvent.Kind.BOSS_MILESTONE
            ).count(),
            2,
        )
        for user in (self.owner, self.friend):
            warrior = WarriorProfile.objects.get(user=user)
            participant = ArenaParticipant.objects.get(arena=arena, user=user)
            self.assertEqual(warrior.xp, 180)
            self.assertEqual(warrior.wins_count, 1)
            self.assertTrue(participant.is_winner)
            self.assertEqual(participant.xp_earned, 180)
            self.assertTrue(
                WarriorMedal.objects.filter(
                    user=user,
                    code="BEAST_SLAYER",
                    arena=arena,
                ).exists()
            )

    def _record_boss_wins(self, user, count=GOD_UNLOCK_THRESHOLD):
        today = timezone.localdate()
        for index in range(count):
            arena = BattleArena.objects.create(
                title=f"Bestia derrotada {index}",
                creator=user,
                mode=BattleArena.Mode.COOP_BOSS,
                metric=BattleArena.Metric.ACTIVE_KCAL,
                status=BattleArena.Status.COMPLETED,
                duration_days=3,
                starts_at=today - timedelta(days=3),
                ends_at=today - timedelta(days=1),
                boss_archetype=BattleArena.BossArchetype.COLOSSUS,
                boss_target_points=100,
                rewards_granted=True,
            )
            ArenaParticipant.objects.create(
                arena=arena,
                user=user,
                status=ArenaParticipant.Status.JOINED,
                is_winner=True,
                score=100,
                joined_at=timezone.now(),
            )

    def test_new_beasts_and_difficulties_scale_targets_with_safe_caps(self):
        cases = (
            ("AMARU", "WARRIOR", 2916),
            ("CIPACTLI", "ELITE", 4192),
            ("FENRIR", "TITAN", 5141),
        )
        for boss, difficulty, expected_target in cases:
            response = self._post_battle(
                title=f"{boss} {difficulty}",
                mode=BattleArena.Mode.COOP_BOSS,
                boss_archetype=boss,
                boss_target_points=0,
                difficulty=difficulty,
                duration_days=3,
                metric=BattleArena.Metric.ACTIVE_KCAL,
            )
            self.assertEqual(response.status_code, 201, response.content)
            arena = BattleArena.objects.get(pk=response.json()["id"])
            self.assertEqual(arena.boss_target_points, expected_target)
            self.assertEqual(arena.difficulty, difficulty)
            self.assertEqual(arena.boss_tier, BattleArena.BossTier.BEAST)

        precision_cap = suggested_boss_target_points(
            BattleArena.Metric.CALORIE_PRECISION,
            30,
            10,
            BattleArena.Difficulty.TITAN,
            "CIPACTLI",
        )
        consistency_cap = suggested_boss_target_points(
            BattleArena.Metric.CONSISTENCY_DAYS,
            30,
            10,
            BattleArena.Difficulty.TITAN,
            "CIPACTLI",
        )
        self.assertEqual(precision_cap, 30_000)
        self.assertEqual(consistency_cap, 30_000)

    def test_warrior_payload_exposes_boss_catalog_and_unlock_progress(self):
        response = self.client.get("/api/v1/arena/warrior/me")

        self.assertEqual(response.status_code, 200, response.content)
        payload = response.json()
        catalog = {boss["code"]: boss for boss in payload["boss_catalog"]}
        self.assertEqual(len(catalog), 10)
        self.assertTrue(catalog["AMARU"]["is_unlocked"])
        self.assertFalse(catalog["SUPAY"]["is_unlocked"])
        self.assertEqual(payload["boss_victories_count"], 0)
        self.assertEqual(payload["gods_unlock_remaining"], GOD_UNLOCK_THRESHOLD)
        self.assertFalse(payload["gods_unlocked"])

    def test_gods_are_locked_until_three_wins_and_invited_friends_can_join(self):
        self._authenticate(self.owner)
        locked = self._post_battle(
            mode=BattleArena.Mode.COOP_BOSS,
            boss_archetype="SUPAY",
            boss_target_points=100,
        )
        self.assertEqual(locked.status_code, 403)
        self.assertIn("Derrota 3 jefes cooperativos más", locked.json()["error"]["message"])

        self._record_boss_wins(self.owner)
        warrior_response = self.client.get("/api/v1/arena/warrior/me")
        self.assertEqual(warrior_response.status_code, 200)
        self.assertEqual(
            warrior_response.json()["boss_victories_count"],
            GOD_UNLOCK_THRESHOLD,
        )
        unlocked = self._post_battle(
            mode=BattleArena.Mode.COOP_BOSS,
            boss_archetype="SUPAY",
            boss_target_points=100,
            difficulty=BattleArena.Difficulty.ELITE,
        )
        self.assertEqual(unlocked.status_code, 201, unlocked.content)
        arena = BattleArena.objects.get(pk=unlocked.json()["id"])
        self.assertEqual(arena.boss_tier, BattleArena.BossTier.GOD)

        self._authenticate(self.friend)
        accepted = self.client.post(f"/api/v1/arena/battles/{arena.id}/accept")
        self.assertEqual(accepted.status_code, 200, accepted.content)

    def test_god_victory_scales_xp_grants_mythic_medal_and_updates_unlock_count(self):
        self._record_boss_wins(self.owner)
        created = self._post_battle(
            mode=BattleArena.Mode.COOP_BOSS,
            metric=BattleArena.Metric.ACTIVE_KCAL,
            difficulty=BattleArena.Difficulty.ELITE,
            boss_archetype=BattleArena.BossArchetype.ARES,
            boss_target_points=100,
        )
        self.assertEqual(created.status_code, 201, created.content)
        arena = BattleArena.objects.get(pk=created.json()["id"])
        self._authenticate(self.friend)
        self.assertEqual(
            self.client.post(f"/api/v1/arena/battles/{arena.id}/accept").status_code,
            200,
        )

        today = timezone.localdate()
        self._exercise(self.owner, today, 70)
        self._exercise(self.friend, today, 50)
        sync_arena_scores(arena)
        arena.refresh_from_db()

        self.assertEqual(arena.status, BattleArena.Status.COMPLETED)
        for user in (self.owner, self.friend):
            participant = ArenaParticipant.objects.get(arena=arena, user=user)
            self.assertEqual(participant.xp_earned, 400)
            medal = WarriorMedal.objects.get(user=user, code="GOD_SLAYER")
            self.assertEqual(medal.tier, WarriorMedal.Tier.MYTHIC)
        self.assertTrue(
            WarriorMedal.objects.filter(
                user=self.owner,
                code="PANTHEON_CONQUEROR",
                tier=WarriorMedal.Tier.MYTHIC,
            ).exists()
        )
        self.assertEqual(
            WarriorProfile.objects.get(user=self.owner).boss_victories_count,
            4,
        )

    def test_squad_war_creates_asymmetric_1v3_and_2v4_with_team_invites(self):
        team_a_friend = self._create_squad_friend(1)
        team_b_friends = [self.friend] + [
            self._create_squad_friend(index) for index in range(2, 5)
        ]

        one_vs_three = self._post_squad_war(
            team_b_friend_ids=[user.id for user in team_b_friends[:3]],
        )
        self.assertEqual(one_vs_three.status_code, 201, one_vs_three.content)
        first_arena = BattleArena.objects.get(pk=one_vs_three.json()["id"])
        self.assertEqual(first_arena.status, BattleArena.Status.ACTIVE)
        self.assertEqual(first_arena.team_a_name, "Legión Carmesí")
        self.assertEqual(first_arena.team_b_name, "Guardia Obsidiana")
        self.assertEqual(first_arena.starts_at, timezone.localdate())
        self.assertEqual(first_arena.ends_at, timezone.localdate() + timedelta(days=6))
        creator_participant = ArenaParticipant.objects.get(
            arena=first_arena,
            user=self.owner,
        )
        self.assertEqual(creator_participant.team, ArenaParticipant.Team.A)
        self.assertEqual(creator_participant.status, ArenaParticipant.Status.JOINED)
        for invitee in team_b_friends[:3]:
            participant = ArenaParticipant.objects.get(arena=first_arena, user=invitee)
            self.assertEqual(participant.team, ArenaParticipant.Team.B)
            self.assertEqual(participant.status, ArenaParticipant.Status.INVITED)
            notice = InAppNotification.objects.get(
                recipient=invitee,
                kind=InAppNotification.Kind.CHALLENGE_INVITE,
                payload__arena_id=first_arena.id,
            )
            self.assertIn("Guardia Obsidiana", notice.body)
            self.assertEqual(notice.payload["team"], "B")

        two_vs_four = self._post_squad_war(
            team_a_friend_ids=[team_a_friend.id],
            team_b_friend_ids=[user.id for user in team_b_friends],
            team_a_name="  Legión Solar  ",
            team_b_name="  Guardia Lunar  ",
        )
        self.assertEqual(two_vs_four.status_code, 201, two_vs_four.content)
        second_arena = BattleArena.objects.get(pk=two_vs_four.json()["id"])
        self.assertEqual(second_arena.team_a_name, "Legión Solar")
        self.assertEqual(second_arena.team_b_name, "Guardia Lunar")
        summary = two_vs_four.json()["squad_summary"]
        self.assertEqual(summary["team_a"]["joined_count"], 1)
        self.assertEqual(summary["team_a"]["invited_count"], 1)
        self.assertEqual(summary["team_b"]["invited_count"], 4)
        self.assertTrue(summary["is_asymmetric"])
        self.assertEqual(summary["scoring_rule"], "average_per_active_warrior")
        friends_payload = self.client.get("/api/v1/arena/friends").json()["friends"]
        self.assertTrue(
            all(item["user_id"] for item in friends_payload)
        )

    def test_squad_war_rejects_missing_rivals_duplicates_self_and_nonfriends(self):
        accepted = self._create_squad_friend(1)
        missing_b = self._post_squad_war(team_a_friend_ids=[accepted.id])
        self.assertEqual(missing_b.status_code, 400)
        self.assertEqual(missing_b.json()["error"]["code"], "escuadron_b_vacio")

        repeated = self._post_squad_war(
            team_a_friend_ids=[accepted.id],
            team_b_friend_ids=[accepted.id],
        )
        self.assertEqual(repeated.status_code, 400)
        self.assertEqual(
            repeated.json()["error"]["code"],
            "invitaciones_duplicadas",
        )

        not_a_friend = self._post_squad_war(
            team_a_friend_ids=[accepted.id],
            team_b_friend_ids=[self.other.id],
        )
        self.assertEqual(not_a_friend.status_code, 400)
        self.assertEqual(not_a_friend.json()["error"]["code"], "amigo_no_aceptado")

        creator_invited = self._post_squad_war(
            team_b_friend_ids=[self.owner.id, accepted.id],
        )
        self.assertEqual(creator_invited.status_code, 400)
        self.assertEqual(
            creator_invited.json()["error"]["code"],
            "creador_como_invitado",
        )

    def test_squad_war_uses_average_to_decide_asymmetric_winner_and_rewards_medals(self):
        team_a_friend = self._create_squad_friend(1)
        team_b_friends = [self.friend] + [
            self._create_squad_friend(index) for index in range(2, 5)
        ]
        created = self._post_squad_war(
            team_a_friend_ids=[team_a_friend.id],
            team_b_friend_ids=[user.id for user in team_b_friends],
            difficulty=BattleArena.Difficulty.ELITE,
            team_a_name="Legión Carmesí",
            team_b_name="Guardia Obsidiana",
        )
        self.assertEqual(created.status_code, 201, created.content)
        arena = BattleArena.objects.get(pk=created.json()["id"])
        self._accept_squad_invites(arena, [team_a_friend, *team_b_friends])

        end_date = timezone.localdate() - timedelta(days=1)
        self._set_squad_dates(arena, end_date)
        for user, kcal in (
            (self.owner, 100),
            (team_a_friend, 80),
            (team_b_friends[0], 60),
            (team_b_friends[1], 60),
            (team_b_friends[2], 60),
            (team_b_friends[3], 60),
        ):
            self._exercise(user, end_date, kcal)

        sync_arena_scores(arena)
        arena.refresh_from_db()
        self.assertEqual(arena.status, BattleArena.Status.COMPLETED)
        payload = self.client.get(
            f"/api/v1/arena/battles/{arena.id}"
        ).json()
        summary = payload["squad_summary"]
        self.assertEqual(summary["team_a"]["avg_score"], 90.0)
        self.assertEqual(summary["team_a"]["raw_total"], 180.0)
        self.assertEqual(summary["team_b"]["avg_score"], 60.0)
        self.assertEqual(summary["team_b"]["raw_total"], 240.0)
        self.assertTrue(summary["team_a"]["is_winner"])
        self.assertTrue(summary["team_a"]["is_underdog"])
        self.assertFalse(summary["team_b"]["is_winner"])
        self.assertTrue(summary["is_asymmetric"])
        self.assertEqual(summary["mvp_user_id"], self.owner.id)

        for winner in (self.owner, team_a_friend):
            warrior = WarriorProfile.objects.get(user=winner)
            self.assertEqual(warrior.wins_count, 1)
            participant = ArenaParticipant.objects.get(arena=arena, user=winner)
            self.assertEqual(participant.xp_earned, 250)
            self.assertTrue(
                WarriorMedal.objects.filter(
                    user=winner,
                    code="UNDERDOG_VICTOR",
                    tier=WarriorMedal.Tier.GOLD,
                ).exists()
            )
        self.assertTrue(
            WarriorMedal.objects.filter(
                user=self.owner,
                code="SQUAD_MVP",
                tier=WarriorMedal.Tier.SILVER,
            ).exists()
        )
        self.assertFalse(
            WarriorMedal.objects.filter(
                user=team_a_friend,
                code="SQUAD_MVP",
            ).exists()
        )
        medal_count = WarriorMedal.objects.filter(user=self.owner).count()
        evaluate_and_grant_medals(self.owner, arena=arena)
        evaluate_and_grant_medals(self.owner, arena=arena)
        self.assertEqual(WarriorMedal.objects.filter(user=self.owner).count(), medal_count)

    def test_squad_war_overtake_notifies_only_the_displaced_team(self):
        team_a_friend = self._create_squad_friend(1)
        team_b_friends = [self.friend, self._create_squad_friend(2)]
        created = self._post_squad_war(
            team_a_friend_ids=[team_a_friend.id],
            team_b_friend_ids=[user.id for user in team_b_friends],
        )
        self.assertEqual(created.status_code, 201, created.content)
        arena = BattleArena.objects.get(pk=created.json()["id"])
        self._accept_squad_invites(arena, [team_a_friend, *team_b_friends])

        today = timezone.localdate()
        self._set_squad_dates(arena, today)
        for user, kcal in (
            (self.owner, 120),
            (team_a_friend, 80),
            (team_b_friends[0], 50),
            (team_b_friends[1], 50),
        ):
            self._exercise(user, today, kcal)
        sync_arena_scores(arena)
        arena.refresh_from_db()
        self.assertEqual(arena.leading_team, "A")
        self.assertFalse(
            ArenaEvent.objects.filter(
                arena=arena,
                kind=ArenaEvent.Kind.OVERTAKE,
            ).exists()
        )

        self._exercise(team_b_friends[0], today, 60)
        self._exercise(team_b_friends[1], today, 60)
        sync_arena_scores(arena)
        arena.refresh_from_db()

        self.assertEqual(arena.leading_team, "B")
        self.assertEqual(
            ArenaEvent.objects.filter(
                arena=arena,
                kind=ArenaEvent.Kind.OVERTAKE,
            ).count(),
            1,
        )
        notifications = InAppNotification.objects.filter(
            kind=InAppNotification.Kind.ARENA_OVERTAKE,
            payload__arena_id=arena.id,
        )
        self.assertSetEqual(
            set(notifications.values_list("recipient_id", flat=True)),
            {self.owner.id, team_a_friend.id},
        )

    def test_squad_war_nudge_scopes_notify_only_allies_or_enemies(self):
        ally = self._create_squad_friend(1)
        enemy = self._create_squad_friend(2)
        created = self._post_squad_war(
            team_a_friend_ids=[ally.id],
            team_b_friend_ids=[enemy.id],
        )
        self.assertEqual(created.status_code, 201, created.content)
        arena = BattleArena.objects.get(pk=created.json()["id"])
        self._accept_squad_invites(arena, [ally, enemy])

        ally_nudge = self.client.post(
            f"/api/v1/arena/battles/{arena.id}/nudge",
            data={
                "message": "¡Vamos, escuadrón!",
                "target_scope": "ALLY_TEAM",
            },
            content_type="application/json",
        )
        self.assertEqual(ally_nudge.status_code, 201, ally_nudge.content)
        ally_notices = InAppNotification.objects.filter(
            kind=InAppNotification.Kind.ARENA_NUDGE,
            payload__arena_id=arena.id,
        )
        self.assertSetEqual(
            set(ally_notices.values_list("recipient_id", flat=True)),
            {ally.id},
        )

        ArenaParticipant.objects.filter(arena=arena, user=self.owner).update(
            last_nudged_at=None
        )
        enemy_nudge = self.client.post(
            f"/api/v1/arena/battles/{arena.id}/nudge",
            data={
                "message": "¡Te alcanzaremos!",
                "target_scope": "ENEMY_TEAM",
            },
            content_type="application/json",
        )
        self.assertEqual(enemy_nudge.status_code, 201, enemy_nudge.content)
        notices_by_user = (
            InAppNotification.objects.filter(
                kind=InAppNotification.Kind.ARENA_NUDGE,
                payload__arena_id=arena.id,
            )
            .values("recipient_id")
            .annotate(count=Count("id"))
        )
        self.assertEqual(
            {
                item["recipient_id"]: item["count"]
                for item in notices_by_user
            },
            {ally.id: 1, enemy.id: 1},
        )

    def test_squad_war_without_joined_rival_closes_without_rewards(self):
        ally = self._create_squad_friend(1)
        enemy = self._create_squad_friend(2)
        created = self._post_squad_war(
            team_a_friend_ids=[ally.id],
            team_b_friend_ids=[enemy.id],
        )
        self.assertEqual(created.status_code, 201, created.content)
        arena = BattleArena.objects.get(pk=created.json()["id"])
        self._accept_squad_invites(arena, [ally])

        end_date = timezone.localdate() - timedelta(days=1)
        self._set_squad_dates(arena, end_date)
        self._exercise(self.owner, end_date, 200)
        self._exercise(ally, end_date, 150)
        sync_arena_scores(arena)
        arena.refresh_from_db()
        self.assertEqual(arena.status, BattleArena.Status.COMPLETED)
        self.assertTrue(arena.rewards_granted)
        for user in (self.owner, ally):
            participant = ArenaParticipant.objects.get(arena=arena, user=user)
            self.assertFalse(participant.is_winner)
            self.assertEqual(participant.xp_earned, 0)
            warrior = WarriorProfile.objects.get(user=user)
            self.assertEqual(warrior.xp, 0)
            self.assertEqual(warrior.wins_count, 0)
        finished_event = ArenaEvent.objects.get(
            arena=arena,
            kind=ArenaEvent.Kind.ARENA_FINISHED,
        )
        self.assertIn("sin participación rival", finished_event.message)
        self.assertEqual(
            InAppNotification.objects.filter(
                recipient__in=[self.owner, ally],
                kind=InAppNotification.Kind.ARENA_FINISHED,
                payload__arena_id=arena.id,
            ).count(),
            2,
        )
        sync_arena_scores(arena)
        self.assertEqual(
            ArenaEvent.objects.filter(
                arena=arena,
                kind=ArenaEvent.Kind.ARENA_FINISHED,
            ).count(),
            1,
        )
