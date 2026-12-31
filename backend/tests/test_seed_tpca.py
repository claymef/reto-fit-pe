import json
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from nutrition.models import FoodReference


def fixture_rows(count=40):
    return [
        {
            "source_code": f"TEST-{index:02}",
            "name": f"Alimento de prueba {index:02}",
            "category": "Prueba",
            "kcal_100g": "100.00",
            "protein_100g": "5.00",
            "carbohydrate_100g": "10.00",
            "fat_100g": "2.00",
            "source_edition": "Fixture de pruebas",
            "source_reference": f"Registro ficticio {index:02}",
        }
        for index in range(count)
    ]


class SeedTpcaTests(TestCase):
    def run_seed(self, rows):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tpca.json"
            path.write_text(json.dumps(rows), encoding="utf-8")
            call_command("seed_tpca", file=path, verbosity=0)

    def test_upserts_exactly_40_without_deleting_unrelated_foods(self):
        FoodReference.objects.create(
            source_code="EXTERNAL-1",
            name="Alimento externo",
            category="Prueba",
            kcal_100g=1,
            protein_100g=1,
            carbohydrate_100g=1,
            fat_100g=1,
            source_edition="Otra fuente",
            source_reference="Referencia externa",
        )
        rows = fixture_rows()
        self.run_seed(rows)
        rows[0]["kcal_100g"] = "125.00"
        self.run_seed(rows)

        self.assertEqual(FoodReference.objects.count(), 41)
        self.assertEqual(
            FoodReference.objects.get(source_code="TEST-00").kcal_100g, 125
        )
        self.assertEqual(
            FoodReference.objects.get(source_code="TEST-00").source_reference,
            "Registro ficticio 00",
        )
        self.assertTrue(FoodReference.objects.filter(source_code="EXTERNAL-1").exists())

    def test_rejects_a_dataset_with_other_than_40_rows(self):
        with self.assertRaisesMessage(CommandError, "exactamente 40"):
            self.run_seed(fixture_rows(39))

    def test_rejects_duplicate_source_codes_before_writing(self):
        rows = fixture_rows()
        rows[1]["source_code"] = rows[0]["source_code"]

        with self.assertRaisesMessage(CommandError, "duplicado"):
            self.run_seed(rows)
        self.assertEqual(FoodReference.objects.count(), 0)
