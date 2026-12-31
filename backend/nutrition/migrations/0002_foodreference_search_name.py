import unicodedata

from django.db import migrations, models


def _normalize(value):
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return " ".join(
        "".join(
            character
            for character in normalized
            if not unicodedata.combining(character)
        ).split()
    )


def populate_search_names(apps, schema_editor):
    food_model = apps.get_model("nutrition", "FoodReference")
    database = schema_editor.connection.alias
    for food in food_model.objects.using(database).only("id", "name").iterator():
        food.search_name = _normalize(food.name)
        food.save(using=database, update_fields=["search_name"])


class Migration(migrations.Migration):
    dependencies = [
        ("nutrition", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="foodreference",
            name="search_name",
            field=models.CharField(db_index=True, default="", editable=False, max_length=200),
            preserve_default=False,
        ),
        migrations.RunPython(populate_search_names, migrations.RunPython.noop),
    ]
