import unicodedata
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


def normalize_food_name(value):
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return " ".join(
        "".join(
            character
            for character in normalized
            if not unicodedata.combining(character)
        ).split()
    )


class FoodReference(models.Model):
    source_code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=200)
    search_name = models.CharField(max_length=200, db_index=True, editable=False)
    category = models.CharField(max_length=100)
    kcal_100g = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    protein_100g = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    carbohydrate_100g = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    fat_100g = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal("0"))]
    )
    source_edition = models.CharField(max_length=100)
    source_reference = models.CharField(max_length=200)

    class Meta:
        ordering = ["name", "source_code"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.search_name = normalize_food_name(self.name)
        super().save(*args, **kwargs)


class Meal(models.Model):
    class Category(models.TextChoices):
        BREAKFAST = "Desayuno", "Desayuno"
        LUNCH = "Almuerzo", "Almuerzo"
        DINNER = "Cena", "Cena"
        SNACK = "Snack", "Snack"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="meals",
    )
    date = models.DateField()
    category = models.CharField(max_length=10, choices=Category.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["category", "created_at", "id"]

    def __str__(self):
        return f"{self.category} - {self.date}"


class MealItem(models.Model):
    meal = models.ForeignKey(Meal, on_delete=models.CASCADE, related_name="items")
    food = models.ForeignKey(
        FoodReference, on_delete=models.PROTECT, related_name="meal_items"
    )
    grams = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    kcal_total = models.DecimalField(max_digits=10, decimal_places=2)
    protein_total_g = models.DecimalField(max_digits=10, decimal_places=2)
    carbohydrate_total_g = models.DecimalField(max_digits=10, decimal_places=2)
    fat_total_g = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.food.name} ({self.grams} g)"
