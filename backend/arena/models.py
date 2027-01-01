import secrets

from django.conf import settings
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

    class Archetype(models.TextChoices):
        GLADIATOR = "GLADIATOR", "Gladiador"
        CENTURION = "CENTURION", "Centurión"
        SPARTAN = "SPARTAN", "Espartano"
        ATHENA = "ATHENA", "Estratega de Atenea"
        PHARAOH = "PHARAOH", "Faraón"
        ANUBIS = "ANUBIS", "Guardián de Anubis"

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
        max_length=12,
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
        }
        rank_names = civilization_ranks[self.civilization]
        rank_index = min((self.level - 2) // 4, len(rank_names) - 1)
        return rank_names[rank_index]

    @property
    def xp_in_level(self):
        return self.xp % 1000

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
