from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_alter_profile_allergies_restrictions_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="exercise_calorie_mode",
            field=models.CharField(
                choices=[
                    ("FIXED", "Meta fija"),
                    ("HALF", "50% conservador"),
                    ("FULL", "100% dinámico"),
                ],
                default="FIXED",
                max_length=6,
            ),
        ),
    ]
