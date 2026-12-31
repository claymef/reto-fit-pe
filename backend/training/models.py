from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class ExerciseSession(models.Model):
    class Kind(models.TextChoices):
        STRENGTH = "fuerza", "Fuerza"
        CARDIO = "cardio", "Cardio"

    class WeightUnit(models.TextChoices):
        KG = "kg", "kg"
        LB = "lb", "lb"

    class Intensity(models.TextChoices):
        LIGHT = "light", "Ligera"
        MODERATE = "moderate", "Moderada"
        VIGOROUS = "vigorous", "Vigorosa"

    class CardioActivity(models.TextChoices):
        WALKING = "walking", "Caminata"
        ELLIPTICAL = "elliptical", "Elíptica"
        CYCLING = "cycling", "Ciclismo"
        RUNNING = "running", "Correr"
        JUMP_ROPE = "jump_rope", "Saltar cuerda"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="exercise_sessions",
    )
    date = models.DateField()
    kind = models.CharField(max_length=10, choices=Kind.choices)
    weight_unit = models.CharField(
        max_length=2, choices=WeightUnit.choices, default=WeightUnit.KG
    )
    intensity = models.CharField(
        max_length=10, choices=Intensity.choices, default=Intensity.MODERATE
    )
    cardio_activity = models.CharField(
        max_length=12, choices=CardioActivity.choices, blank=True, default=""
    )
    duration_minutes = models.DecimalField(
        max_digits=7, decimal_places=2, null=True, blank=True
    )
    estimated_kcal = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    estimated_kcal_is_manual = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at", "-id"]


class StrengthExercise(models.Model):
    session = models.ForeignKey(
        ExerciseSession, on_delete=models.CASCADE, related_name="strength_exercises"
    )
    exercise_name = models.CharField(max_length=120)

    class Meta:
        ordering = ["id"]


class StrengthSet(models.Model):
    exercise = models.ForeignKey(
        StrengthExercise, on_delete=models.CASCADE, related_name="sets"
    )
    sets = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    repetitions = models.PositiveSmallIntegerField(validators=[MinValueValidator(1)])
    weight_kg = models.DecimalField(
        max_digits=7,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0"))],
    )

    class Meta:
        ordering = ["id"]


