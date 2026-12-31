import unicodedata
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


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
    class SourceType(models.TextChoices):
        TPCA = "TPCA", "TPCA"
        OPEN_FOOD_FACTS = "OPEN_FOOD_FACTS", "Open Food Facts"
        USER_CUSTOM = "USER_CUSTOM", "Personalizado"

    class DishCategory(models.TextChoices):
        STARTERS = "ENTRADAS", "Entradas"
        MAIN_COURSES = "SEGUNDOS", "Segundos"

    code = models.CharField(max_length=40, unique=True)
    barcode = models.CharField(
        max_length=32, null=True, blank=True, db_index=True
    )
    brand = models.CharField(max_length=120, blank=True, default="")
    source_type = models.CharField(
        max_length=20, choices=SourceType.choices, default=SourceType.TPCA
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="custom_foods",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=200)
    search_name = models.CharField(max_length=200, db_index=True, editable=False)
    group_code = models.CharField(max_length=2, blank=True, default="", db_index=True)
    group_name = models.CharField(max_length=100)
    is_prepared_dish = models.BooleanField(default=False, db_index=True)
    dish_category = models.CharField(
        max_length=10,
        choices=DishCategory.choices,
        null=True,
        blank=True,
    )
    calories_kcal = models.DecimalField(
        max_digits=9, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    protein_g = models.DecimalField(
        max_digits=9, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    fat_g = models.DecimalField(
        max_digits=9, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    carbs_g = models.DecimalField(
        max_digits=9, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    sugars_g = models.DecimalField(
        max_digits=9, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    fiber_g = models.DecimalField(
        max_digits=9, decimal_places=3, null=True, blank=True,
        validators=[MinValueValidator(Decimal("0"))],
    )
    iron_mg = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True)
    calcium_mg = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True)
    sodium_mg = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True)
    potassium_mg = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True)
    vitamin_c_mg = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True)
    vitamin_a_ug = models.DecimalField(max_digits=9, decimal_places=3, null=True, blank=True)
    default_portion_grams = models.DecimalField(
        max_digits=7, decimal_places=2, default=Decimal("100")
    )
    default_portion_label = models.CharField(max_length=120, default="100 g")
    source_citation = models.CharField(
        max_length=120, default="TPCA INS/CENAN Perú, 10.ª ed. (2017)"
    )

    class Meta:
        ordering = ["name", "code"]
        constraints = [
            models.UniqueConstraint(
                fields=["created_by", "barcode"],
                condition=(
                    Q(created_by__isnull=False)
                    & Q(barcode__isnull=False)
                    & ~Q(barcode="")
                ),
                name="nutrition_food_user_barcode_uniq",
            )
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.search_name = normalize_food_name(self.name)
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = {*kwargs["update_fields"], "search_name"}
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
    recipe = models.ForeignKey(
        "DishRecipe",
        on_delete=models.SET_NULL,
        related_name="meals",
        null=True,
        blank=True,
    )
    date = models.DateField()
    eaten_at = models.DateTimeField(null=True, blank=True)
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
    fiber_total_g = models.DecimalField(
        max_digits=10, decimal_places=3, default=Decimal("0")
    )

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.food.name} ({self.grams} g)"


class DishRecipe(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="dish_recipes",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=160)
    servings = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal("1"),
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    notes = models.TextField(blank=True, default="", max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name


class DishIngredient(models.Model):
    recipe = models.ForeignKey(
        DishRecipe, on_delete=models.CASCADE, related_name="ingredients"
    )
    food = models.ForeignKey(
        FoodReference, on_delete=models.PROTECT, related_name="recipe_ingredients"
    )
    grams = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    class Meta:
        ordering = ["id"]
