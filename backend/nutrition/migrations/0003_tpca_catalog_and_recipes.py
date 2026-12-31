import decimal

import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("nutrition", "0002_foodreference_search_name"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RenameField(
            model_name="foodreference", old_name="source_code", new_name="code"
        ),
        migrations.RenameField(
            model_name="foodreference", old_name="category", new_name="group_name"
        ),
        migrations.RenameField(
            model_name="foodreference", old_name="kcal_100g", new_name="calories_kcal"
        ),
        migrations.RenameField(
            model_name="foodreference", old_name="protein_100g", new_name="protein_g"
        ),
        migrations.RenameField(
            model_name="foodreference",
            old_name="carbohydrate_100g",
            new_name="carbs_g",
        ),
        migrations.RenameField(
            model_name="foodreference", old_name="fat_100g", new_name="fat_g"
        ),
        migrations.RenameField(
            model_name="foodreference",
            old_name="source_edition",
            new_name="source_citation",
        ),
        migrations.RemoveField(model_name="foodreference", name="source_reference"),
        migrations.AlterField(
            model_name="foodreference",
            name="code",
            field=models.CharField(max_length=40, unique=True),
        ),
        migrations.AlterField(
            model_name="foodreference",
            name="group_name",
            field=models.CharField(max_length=100),
        ),
        migrations.AlterField(
            model_name="foodreference",
            name="calories_kcal",
            field=models.DecimalField(
                blank=True,
                decimal_places=3,
                max_digits=9,
                null=True,
                validators=[django.core.validators.MinValueValidator(decimal.Decimal("0"))],
            ),
        ),
        migrations.AlterField(
            model_name="foodreference",
            name="protein_g",
            field=models.DecimalField(
                blank=True,
                decimal_places=3,
                max_digits=9,
                null=True,
                validators=[django.core.validators.MinValueValidator(decimal.Decimal("0"))],
            ),
        ),
        migrations.AlterField(
            model_name="foodreference",
            name="fat_g",
            field=models.DecimalField(
                blank=True,
                decimal_places=3,
                max_digits=9,
                null=True,
                validators=[django.core.validators.MinValueValidator(decimal.Decimal("0"))],
            ),
        ),
        migrations.AlterField(
            model_name="foodreference",
            name="carbs_g",
            field=models.DecimalField(
                blank=True,
                decimal_places=3,
                max_digits=9,
                null=True,
                validators=[django.core.validators.MinValueValidator(decimal.Decimal("0"))],
            ),
        ),
        migrations.AlterField(
            model_name="foodreference",
            name="source_citation",
            field=models.CharField(
                default="TPCA INS/CENAN Perú, 10.ª ed. (2017)", max_length=120
            ),
        ),
        migrations.AlterModelOptions(
            name="foodreference", options={"ordering": ["name", "code"]}
        ),
        migrations.AddField(
            model_name="foodreference",
            name="group_code",
            field=models.CharField(
                blank=True, db_index=True, default="", max_length=2
            ),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="is_prepared_dish",
            field=models.BooleanField(db_index=True, default=False),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="dish_category",
            field=models.CharField(
                blank=True,
                choices=[("ENTRADAS", "Entradas"), ("SEGUNDOS", "Segundos")],
                max_length=10,
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="fiber_g",
            field=models.DecimalField(
                blank=True,
                decimal_places=3,
                max_digits=9,
                null=True,
                validators=[django.core.validators.MinValueValidator(decimal.Decimal("0"))],
            ),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="iron_mg",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="calcium_mg",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="sodium_mg",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="potassium_mg",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="vitamin_c_mg",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="vitamin_a_ug",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="default_portion_grams",
            field=models.DecimalField(
                decimal_places=2, default=decimal.Decimal("100"), max_digits=7
            ),
        ),
        migrations.AddField(
            model_name="foodreference",
            name="default_portion_label",
            field=models.CharField(default="100 g", max_length=120),
        ),
        migrations.AddField(
            model_name="meal",
            name="eaten_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="mealitem",
            name="fiber_total_g",
            field=models.DecimalField(
                decimal_places=3, default=decimal.Decimal("0"), max_digits=10
            ),
        ),
        migrations.CreateModel(
            name="DishRecipe",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(max_length=160)),
                (
                    "servings",
                    models.DecimalField(
                        decimal_places=2,
                        default=decimal.Decimal("1"),
                        max_digits=6,
                        validators=[
                            django.core.validators.MinValueValidator(
                                decimal.Decimal("0.01")
                            )
                        ],
                    ),
                ),
                ("notes", models.TextField(blank=True, default="", max_length=2000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "user",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="dish_recipes",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ["name", "id"]},
        ),
        migrations.CreateModel(
            name="DishIngredient",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "grams",
                    models.DecimalField(
                        decimal_places=2,
                        max_digits=8,
                        validators=[
                            django.core.validators.MinValueValidator(
                                decimal.Decimal("0.01")
                            )
                        ],
                    ),
                ),
                (
                    "food",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="recipe_ingredients",
                        to="nutrition.foodreference",
                    ),
                ),
                (
                    "recipe",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="ingredients",
                        to="nutrition.dishrecipe",
                    ),
                ),
            ],
            options={"ordering": ["id"]},
        ),
    ]
