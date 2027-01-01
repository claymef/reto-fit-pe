import secrets

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q

FRIEND_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_friend_code():
    suffix = "".join(secrets.choice(FRIEND_CODE_ALPHABET) for _ in range(5))
    return f"RF-{suffix}"


class WarriorProfile(models.Model):
    class Civilization(models.TextChoices):
        ROME = "ROME", "Roma"
        GREECE = "GREECE", "Grecia"
        EGYPT = "EGYPT", "Egipto"
        INCA = "INCA", "Inca"
        AZTEC = "AZTEC", "Azteca"
        NORSE = "NORSE", "Nórdica"

    class Archetype(models.TextChoices):
        GLADIATOR = "GLADIATOR", "Gladiador"
        CENTURION = "CENTURION", "Centurión"
        SPARTAN = "SPARTAN", "Espartano"
        ATHENA = "ATHENA", "Estratega de Atenea"
        PHARAOH = "PHARAOH", "Faraón"
        ANUBIS = "ANUBIS", "Guardián de Anubis"
        AUCA_RUNA = "AUCA_RUNA", "Guerrero Inca"
        CHASQUI = "CHASQUI", "Chasqui de los Andes"
        EAGLE_WARRIOR = "EAGLE_WARRIOR", "Guerrero Águila"
        JAGUAR_WARRIOR = "JAGUAR_WARRIOR", "Guerrero Jaguar"
        BERSERKER = "BERSERKER", "Berserker"
        VALKYRIE = "VALKYRIE", "Valquiria"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="warrior_profile",
    )
    friend_code = models.CharField(
        max_length=8,
        unique=True,
        default=generate_friend_code,
        editable=False,
    )
    display_name = models.CharField(max_length=80)
    civilization = models.CharField(
        max_length=8,
        choices=Civilization.choices,
        default=Civilization.ROME,
    )
    archetype = models.CharField(
        max_length=20,
        choices=Archetype.choices,
        default=Archetype.GLADIATOR,
    )
    battle_motto = models.CharField(max_length=80, blank=True, default="")
    xp = models.PositiveIntegerField(default=0)
    wins_count = models.PositiveIntegerField(default=0)

    @property
    def level(self):
        return self.xp // 1000 + 1

    @property
    def rank_title(self):
        if self.level == 1:
            return "Iniciado"
        civilization_ranks = {
            self.Civilization.ROME: ("Legionario", "Centurión", "Legado"),
            self.Civilization.GREECE: ("Hoplita", "Estratega", "Arconte"),
            self.Civilization.EGYPT: ("Escriba", "Guardián", "Faraón"),
            self.Civilization.INCA: ("Auca", "Chasqui", "Sapa Inca"),
            self.Civilization.AZTEC: ("Guerrero Águila", "Jaguar", "Cuāuhtli"),
            self.Civilization.NORSE: ("Drengr", "Berserker", "Jarl"),
        }
        rank_names = civilization_ranks[self.civilization]
        rank_index = min((self.level - 2) // 4, len(rank_names) - 1)
        return rank_names[rank_index]

    @property
    def xp_in_level(self):
        return self.xp % 1000

    @property
    def boss_victories_count(self):
        return ArenaParticipant.objects.filter(
            user=self.user,
            status=ArenaParticipant.Status.JOINED,
            is_winner=True,
            arena__mode=BattleArena.Mode.COOP_BOSS,
            arena__status=BattleArena.Status.COMPLETED,
        ).count()

    def __str__(self):
        return f"{self.display_name} ({self.friend_code})"


class Friendship(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pendiente"
        ACCEPTED = "ACCEPTED", "Aceptada"
        DECLINED = "DECLINED", "Rechazada"

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="arena_friend_requests_sent",
    )
    addressee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="arena_friend_requests_received",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )
    pair_key = models.CharField(max_length=64, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(requester=F("addressee")),
                name="arena_friendship_distinct_users",
            )
        ]
        indexes = [
            models.Index(
                fields=["addressee", "status"],
                name="arena_friend_add_status_idx",
            ),
            models.Index(
                fields=["requester", "status"],
                name="arena_friend_req_status_idx",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.requester_id is not None and self.addressee_id is not None:
            first_id, second_id = sorted((self.requester_id, self.addressee_id))
            self.pair_key = f"{first_id}:{second_id}"
        super().save(*args, **kwargs)


class InAppNotification(models.Model):
    class Kind(models.TextChoices):
        FRIEND_REQUEST = "FRIEND_REQUEST", "Solicitud de amistad"
        FRIEND_ACCEPTED = "FRIEND_ACCEPTED", "Solicitud aceptada"
        CHALLENGE_INVITE = "CHALLENGE_INVITE", "Invitación a reto"
        ARENA_STARTED = "ARENA_STARTED", "Arena iniciada"
        ARENA_NUDGE = "ARENA_NUDGE", "Aviso de arena"
        ARENA_OVERTAKE = "ARENA_OVERTAKE", "Adelantamiento en arena"
        ARENA_FINISHED = "ARENA_FINISHED", "Arena finalizada"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="arena_notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="arena_notifications_sent",
        null=True,
        blank=True,
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=280)
    payload = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["recipient", "is_read", "-created_at"],
                name="arena_notif_read_date_idx",
            )
        ]


class PushPreference(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="arena_push_preference",
    )
    enabled = models.BooleanField(default=True)
    friend_requests = models.BooleanField(default=True)
    battle_invites = models.BooleanField(default=True)
    arena_activity = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)


class PushSubscription(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="arena_push_subscriptions",
    )
    endpoint = models.URLField(max_length=2048, unique=True)
    p256dh = models.CharField(max_length=128)
    auth = models.CharField(max_length=64)
    user_agent = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]
        indexes = [
            models.Index(fields=["user", "-updated_at"], name="arena_push_user_date_idx"),
        ]


class BattleArena(models.Model):
    class Mode(models.TextChoices):
        DUEL_1V1 = "DUEL_1V1", "Duelo 1 vs 1"
        COLISEUM_GROUP = "COLISEUM_GROUP", "Coliseo grupal"
        COOP_BOSS = "COOP_BOSS", "Jefe cooperativo"
        SQUAD_WAR = "SQUAD_WAR", "Guerra de Escuadrones"

    class Metric(models.TextChoices):
        ACTIVE_KCAL = "ACTIVE_KCAL", "Calorías activas"
        CALORIE_PRECISION = "CALORIE_PRECISION", "Precisión calórica"
        WORKOUT_MINUTES = "WORKOUT_MINUTES", "Minutos de ejercicio"
        CONSISTENCY_DAYS = "CONSISTENCY_DAYS", "Días de constancia"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pendiente"
        ACTIVE = "ACTIVE", "Activa"
        COMPLETED = "COMPLETED", "Completada"
        CANCELLED = "CANCELLED", "Cancelada"

    class BossArchetype(models.TextChoices):
        COLOSSUS = "COLOSSUS", "Coloso de Rodas"
        MINOTAUR = "MINOTAUR", "Minotauro de Creta"
        SPHINX = "SPHINX", "Esfinge de Giza"
        AMARU = "AMARU", "Amaru de los Andes"
        CIPACTLI = "CIPACTLI", "Cipactli Primordial"
        FENRIR = "FENRIR", "Fenrir el Devorador"
        SUPAY = "SUPAY", "Supay / Inti de Fuego"
        HUITZILOPOCHTLI = "HUITZILOPOCHTLI", "Huitzilopochtli"
        ARES = "ARES", "Ares, Dios de la Guerra"
        RA_SUPREME = "RA_SUPREME", "Ra Supremo"

    class Difficulty(models.TextChoices):
        WARRIOR = "WARRIOR", "Guerrero"
        ELITE = "ELITE", "Élite"
        TITAN = "TITAN", "Titán"

    class BossTier(models.TextChoices):
        BEAST = "BEAST", "Bestia"
        GOD = "GOD", "Nivel Dios"

    class Team(models.TextChoices):
        A = "A", "Escuadrón A"
        B = "B", "Escuadrón B"

    title = models.CharField(max_length=100)
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_battle_arenas",
    )
    mode = models.CharField(max_length=20, choices=Mode.choices)
    metric = models.CharField(max_length=24, choices=Metric.choices)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING
    )
    duration_days = models.PositiveSmallIntegerField()
    starts_at = models.DateField(null=True, blank=True)
    ends_at = models.DateField(null=True, blank=True)
    boss_archetype = models.CharField(
        max_length=20, choices=BossArchetype.choices, null=True, blank=True
    )
    difficulty = models.CharField(
        max_length=10,
        choices=Difficulty.choices,
        default=Difficulty.WARRIOR,
    )
    boss_tier = models.CharField(
        max_length=8,
        choices=BossTier.choices,
        default=BossTier.BEAST,
    )
    team_a_name = models.CharField(
        max_length=50,
        blank=True,
        default="Legión Carmesí",
    )
    team_b_name = models.CharField(
        max_length=50,
        blank=True,
        default="Guardia Obsidiana",
    )
    leading_team = models.CharField(
        max_length=1,
        choices=[("", "Sin liderato"), *Team.choices],
        blank=True,
        default="",
    )
    boss_target_points = models.PositiveIntegerField(default=0)
    rewards_granted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["status", "ends_at"],
                name="arena_battle_status_end_idx",
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(duration_days__in=[3, 7, 14, 30]),
                name="arena_battle_duration_valid",
            )
        ]

    def save(self, *args, **kwargs):
        if self.mode == self.Mode.COOP_BOSS and self.boss_archetype:
            god_archetypes = {
                self.BossArchetype.SUPAY,
                self.BossArchetype.HUITZILOPOCHTLI,
                self.BossArchetype.ARES,
                self.BossArchetype.RA_SUPREME,
            }
            tier = (
                self.BossTier.GOD
                if self.boss_archetype in god_archetypes
                else self.BossTier.BEAST
            )
            if self.boss_tier != tier:
                self.boss_tier = tier
                update_fields = kwargs.get("update_fields")
                if update_fields is not None:
                    kwargs["update_fields"] = set(update_fields) | {"boss_tier"}
        super().save(*args, **kwargs)


class ArenaParticipant(models.Model):
    class Status(models.TextChoices):
        INVITED = "INVITED", "Invitado"
        JOINED = "JOINED", "Unido"
        DECLINED = "DECLINED", "Rechazado"

    class Team(models.TextChoices):
        NONE = "", "Sin equipo"
        A = "A", "Escuadrón A"
        B = "B", "Escuadrón B"

    arena = models.ForeignKey(
        BattleArena,
        on_delete=models.CASCADE,
        related_name="participants",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="arena_participations",
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.INVITED
    )
    team = models.CharField(
        max_length=1,
        choices=Team.choices,
        blank=True,
        default=Team.NONE,
    )
    score = models.FloatField(default=0, validators=[MinValueValidator(0)])
    sessions_count = models.PositiveIntegerField(default=0)
    is_winner = models.BooleanField(default=False)
    xp_earned = models.PositiveIntegerField(default=0)
    joined_at = models.DateTimeField(null=True, blank=True)
    last_nudged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-score", "joined_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["arena", "user"],
                name="arena_participant_unique_user",
            )
        ]
        indexes = [
            models.Index(
                fields=["user", "status"],
                name="arena_part_user_status_idx",
            )
        ]


class ArenaEvent(models.Model):
    class Kind(models.TextChoices):
        ARENA_CREATED = "ARENA_CREATED", "Arena creada"
        PLAYER_JOINED = "PLAYER_JOINED", "Guerrero unido"
        ARENA_STARTED = "ARENA_STARTED", "Arena iniciada"
        PROGRESS_UPDATE = "PROGRESS_UPDATE", "Progreso actualizado"
        OVERTAKE = "OVERTAKE", "Adelantamiento"
        NUDGE = "NUDGE", "Ánimo"
        BOSS_MILESTONE = "BOSS_MILESTONE", "Hito del jefe"
        ARENA_FINISHED = "ARENA_FINISHED", "Arena finalizada"

    arena = models.ForeignKey(
        BattleArena,
        on_delete=models.CASCADE,
        related_name="events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="arena_events",
        null=True,
        blank=True,
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    message = models.CharField(max_length=240)
    points_delta = models.IntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(
                fields=["arena", "-created_at"],
                name="arena_event_feed_idx",
            )
        ]


class WarriorMedal(models.Model):
    class Tier(models.TextChoices):
        BRONZE = "BRONZE", "Bronce"
        SILVER = "SILVER", "Plata"
        GOLD = "GOLD", "Oro"
        MYTHIC = "MYTHIC", "Mítico"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="warrior_medals",
    )
    code = models.CharField(max_length=50)
    tier = models.CharField(max_length=10, choices=Tier.choices)
    arena = models.ForeignKey(
        BattleArena,
        on_delete=models.SET_NULL,
        related_name="warrior_medals",
        null=True,
        blank=True,
    )
    earned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-earned_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "code"],
                name="arena_warrior_medal_unique",
            )
        ]
