import json
from io import StringIO
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from nutrition.models import DishIngredient, DishRecipe, FoodReference
from nutrition.management.commands.seed_tpca import (
    CATALOG_PATH,
    _nutrient_value,
    _sanitize_nutrients,
)


class SeedTpcaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_tpca", verbosity=0)

    def test_imports_catalog_and_averages_preparation_strata(self):
        self.assertEqual(FoodReference.objects.count(), 1405)
        self.assertEqual(
            FoodReference.objects.filter(is_prepared_dish=False).count(), 928
        )
        self.assertEqual(
            FoodReference.objects.filter(is_prepared_dish=True).count(), 477
        )

        ingredient = FoodReference.objects.get(code="A1")
        self.assertEqual(ingredient.group_code, "A")
        self.assertEqual(ingredient.group_name, "Cereales y derivados")
        self.assertEqual(ingredient.default_portion_grams, 100)
        self.assertEqual(
            ingredient.source_citation, "TPCA INS/CENAN Perú, 10.ª ed. (2017)"
        )

        starter = FoodReference.objects.get(code="SE1")
        self.assertEqual(starter.dish_category, "ENTRADAS")
        self.assertEqual(starter.default_portion_grams, 250)
        self.assertEqual(starter.calories_kcal, Decimal("42.4"))
        self.assertEqual(starter.protein_g, Decimal("2.38"))
        self.assertEqual(starter.fiber_g, Decimal("0.36"))

        main_dish = FoodReference.objects.filter(
            is_prepared_dish=True, dish_category="SEGUNDOS"
        ).first()
        self.assertEqual(main_dish.default_portion_grams, 350)

    def test_command_is_idempotent_and_loads_only_system_recipes(self):
        output = StringIO()
        with patch.object(
            FoodReference.objects,
            "in_bulk",
            wraps=FoodReference.objects.in_bulk,
        ) as in_bulk:
            call_command("seed_tpca", stdout=output, verbosity=0)

        self.assertEqual(FoodReference.objects.count(), 1405)
        self.assertEqual(
            FoodReference.objects.filter(is_prepared_dish=False).count(), 928
        )
        self.assertEqual(FoodReference.objects.filter(is_prepared_dish=True).count(), 477)
        self.assertEqual(DishRecipe.objects.filter(user__isnull=True).count(), 6)
        self.assertEqual(DishRecipe.objects.count(), 6)
        self.assertEqual(
            DishRecipe.objects.filter(user__isnull=True)
            .values("name")
            .distinct()
            .count(),
            6,
        )
        self.assertEqual(DishIngredient.objects.count(), 20)
        self.assertEqual(
            len(
                {
                    (recipe_id, food_id)
                    for recipe_id, food_id in DishIngredient.objects.values_list(
                        "recipe_id", "food_id"
                    )
                }
            ),
            20,
        )
        self.assertIn(
            "Alimentos: 928 procesados (0 nuevos, 0 actualizados).",
            output.getvalue(),
        )
        self.assertIn(
            "Preparaciones consolidadas: 477 platos (0 nuevos, 0 actualizados).",
            output.getvalue(),
        )
        recipe = DishRecipe.objects.get(name="Avena con leche y huevo")
        self.assertSetEqual(
            set(recipe.ingredients.values_list("food__code", flat=True)),
            {"A7", "G11", "J3"},
        )
        in_bulk.assert_called_once_with(field_name="code")
        for phase in (
            "JSON leído",
            "Alimentos:",
            "Preparaciones consolidadas:",
            "Recetas base:",
            "completado en",
        ):
            self.assertIn(phase, output.getvalue())

    def test_command_updates_existing_food_and_recipe_ingredients(self):
        food = FoodReference.objects.get(code="A1")
        original_name = food.name
        food.name = "Nombre temporal"
        food.save()

        recipe = DishRecipe.objects.get(name="Avena con leche y huevo")
        ingredient = recipe.ingredients.get(food__code="A7")
        ingredient.grams = 999
        ingredient.save(update_fields=["grams"])

        with patch.object(
            FoodReference.objects,
            "bulk_update",
            wraps=FoodReference.objects.bulk_update,
        ) as bulk_update:
            call_command("seed_tpca", verbosity=0)

        food.refresh_from_db()
        ingredient.refresh_from_db()
        self.assertNotEqual(food.name, "Nombre temporal")
        self.assertEqual(food.name, original_name)
        self.assertEqual(ingredient.grams, Decimal("40"))
        self.assertTrue(
            any(
                call.kwargs.get("batch_size") == 250
                for call in bulk_update.call_args_list
            )
        )
        self.assertEqual(len(bulk_update.call_args_list), 1)

    def test_missing_food_uses_bulk_create_with_batch_size_250(self):
        FoodReference.objects.get(code="A1").delete()
        with patch.object(
            FoodReference.objects,
            "bulk_create",
            wraps=FoodReference.objects.bulk_create,
        ) as bulk_create:
            call_command("seed_tpca", verbosity=0)

        self.assertTrue(
            any(
                call.kwargs.get("batch_size") == 250
                for call in bulk_create.call_args_list
            )
        )
        self.assertEqual(FoodReference.objects.filter(is_prepared_dish=False).count(), 928)

    def test_import_sanitizes_nulls_traces_and_corrupted_region_names(self):
        data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
        raw_rows = data["alimentos"]

        self.assertEqual(_nutrient_value("traza", required=False), Decimal("0"))
        row_with_trace = next(
            row for row in raw_rows if row["nutrientes"].get("tiamina_mg") == "traza"
        )
        self.assertEqual(
            _sanitize_nutrients(row_with_trace["nutrientes"])["tiamina_mg"],
            Decimal("0"),
        )

        null_macro = next(
            row
            for row in raw_rows
            if any(
                row["nutrientes"].get(field) is None
                for field in ("energia_kcal", "proteinas_g", "grasa_total_g", "carbohidratos_totales_g")
            )
        )
        imported_null_macro = FoodReference.objects.get(code=null_macro["codigo"])
        macro_fields = {
            "energia_kcal": "calories_kcal",
            "proteinas_g": "protein_g",
            "grasa_total_g": "fat_g",
            "carbohidratos_totales_g": "carbs_g",
        }
        for source_field, model_field in macro_fields.items():
            raw_value = null_macro["nutrientes"][source_field]
            expected = Decimal("0") if raw_value is None else Decimal(str(raw_value))
            self.assertEqual(getattr(imported_null_macro, model_field), expected)

        null_fiber = next(
            row for row in raw_rows if row["nutrientes"].get("fibra_dietaria_g") is None
        )
        self.assertIsNone(FoodReference.objects.get(code=null_fiber["codigo"]).fiber_g)
        names = list(FoodReference.objects.values_list("name", flat=True))
        self.assertTrue(any("(Puno)" in name for name in names))
        self.assertTrue(any("(Junín)" in name for name in names))
        self.assertFalse(any("\ufffd" in name for name in names))
