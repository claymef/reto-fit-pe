import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from nutrition.models import FoodReference, normalize_food_name

REQUIRED_FIELDS = {
    "source_code",
    "name",
    "category",
    "kcal_100g",
    "protein_100g",
    "carbohydrate_100g",
    "fat_100g",
    "source_edition",
    "source_reference",
}
NUTRIENT_FIELDS = (
    "kcal_100g",
    "protein_100g",
    "carbohydrate_100g",
    "fat_100g",
)


class Command(BaseCommand):
    help = "Carga o actualiza 40 alimentos desde un archivo JSON con procedencia declarada."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            type=Path,
            default=Path(__file__).resolve().parents[2] / "data" / "tpca_foods.json",
            help="Ruta al archivo JSON con 40 alimentos y sus referencias.",
        )

    def handle(self, *args, **options):
        source_file = options["file"]
        if not source_file.is_file():
            raise CommandError(
                f"No se encontró {source_file}. Proporciona con --file un JSON "
                "con exactamente 40 alimentos y referencias verificables."
            )

        try:
            data = json.loads(source_file.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CommandError(f"No se pudo leer el archivo de alimentos: {exc}") from exc

        if not isinstance(data, list) or len(data) != 40:
            raise CommandError("El archivo debe contener exactamente 40 alimentos.")

        validated_foods = self._validate_rows(data)
        with transaction.atomic():
            FoodReference.objects.bulk_create(
                validated_foods,
                update_conflicts=True,
                unique_fields=["source_code"],
                update_fields=[
                    "name",
                    "search_name",
                    "category",
                    *NUTRIENT_FIELDS,
                    "source_edition",
                    "source_reference",
                ],
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Se cargaron o actualizaron {len(validated_foods)} alimentos del catálogo."
            )
        )

    def _validate_rows(self, rows):
        validated = []
        seen_codes = set()
        for index, row in enumerate(rows, start=1):
            if not isinstance(row, dict) or REQUIRED_FIELDS - row.keys():
                missing = REQUIRED_FIELDS - row.keys() if isinstance(row, dict) else REQUIRED_FIELDS
                raise CommandError(
                    f"Fila {index}: faltan campos requeridos: {', '.join(sorted(missing))}."
                )
            for field in ("source_code", "name", "category", "source_edition", "source_reference"):
                if not isinstance(row[field], str) or not row[field].strip():
                    raise CommandError(f"Fila {index}: {field} debe ser texto no vacío.")
            clean_text = {
                field: row[field].strip()
                for field in ("source_code", "name", "category", "source_edition", "source_reference")
            }
            field_limits = {
                "source_code": 40,
                "name": 200,
                "category": 100,
                "source_edition": 100,
                "source_reference": 200,
            }
            too_long = [
                field for field, limit in field_limits.items()
                if len(clean_text[field]) > limit
            ]
            if too_long:
                raise CommandError(
                    f"Fila {index}: campos exceden su longitud permitida: {', '.join(too_long)}."
                )
            if clean_text["source_code"] in seen_codes:
                raise CommandError(f"Fila {index}: el código de referencia está duplicado.")
            seen_codes.add(clean_text["source_code"])

            nutrient_values = {}
            for field in NUTRIENT_FIELDS:
                try:
                    value = Decimal(str(row[field]))
                except (InvalidOperation, TypeError, ValueError) as exc:
                    raise CommandError(f"Fila {index}: {field} debe ser un número válido.") from exc
                if not value.is_finite() or value < 0:
                    raise CommandError(f"Fila {index}: {field} debe ser un número no negativo.")
                if value.as_tuple().exponent < -2 or value.adjusted() > 5:
                    raise CommandError(
                        f"Fila {index}: {field} excede la precisión admitida de ocho dígitos y dos decimales."
                    )
                nutrient_values[field] = value

            validated.append(
                FoodReference(
                    **clean_text,
                    search_name=normalize_food_name(clean_text["name"]),
                    **nutrient_values,
                )
            )
        return validated
