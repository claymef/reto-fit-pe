from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class AccountManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("El correo electrónico es obligatorio.")
        if not password:
            raise ValueError("La contraseña es obligatoria.")
        user = self.model(email=self.normalize_email(email).lower(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("La cuenta de administración debe tener permisos elevados.")
        return self.create_user(email, password, **extra_fields)


class Account(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(max_length=254, unique=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    objects = AccountManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email


class Profile(models.Model):
    class Sex(models.TextChoices):
        HOMBRE = "hombre", "Hombre"
        MUJER = "mujer", "Mujer"

    class WorkActivityLevel(models.TextChoices):
        SEDENTARIO = "sedentario", "Sedentario"
        LIGERO = "ligero", "Ligero"
        MODERADO = "moderado", "Moderado"
        INTENSO = "intenso", "Intenso"

    class ExerciseCalorieMode(models.TextChoices):
        FIXED = "FIXED", "Meta fija"
        HALF = "HALF", "50% conservador"
        FULL = "FULL", "100% dinámico"

    user = models.OneToOneField(
        "accounts.Account", on_delete=models.CASCADE, related_name="profile"
    )
    full_name = models.CharField(max_length=200, blank=True)
    sex = models.CharField(max_length=10, choices=Sex.choices, blank=True)
    age = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(18), MaxValueValidator(120)]
    )
    height_cm = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(100), MaxValueValidator(250)],
    )
    current_weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(25), MaxValueValidator(500)],
    )
    goal_weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(25), MaxValueValidator(500)],
    )
    profession = models.CharField(max_length=120, blank=True)
    work_activity_level = models.CharField(
        max_length=12, choices=WorkActivityLevel.choices, blank=True
    )
    gym_days_per_week = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(7)]
    )
    allergies_restrictions = models.TextField(blank=True, default="", max_length=2000)
    routine_notes = models.TextField(blank=True, default="", max_length=4000)
    bmr_kcal = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True
    )
    base_tdee_kcal = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True
    )
    daily_calorie_goal_kcal = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True
    )
    exercise_calorie_mode = models.CharField(
        max_length=6,
        choices=ExerciseCalorieMode.choices,
        default=ExerciseCalorieMode.FIXED,
    )
    protein_goal_g = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True
    )
    carbohydrate_goal_g = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True
    )
    fat_goal_g = models.DecimalField(
        max_digits=9, decimal_places=2, null=True, blank=True
    )
    is_complete = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.full_name or self.user.email
