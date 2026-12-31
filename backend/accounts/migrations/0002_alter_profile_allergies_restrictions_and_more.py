# Generada por Django 5.2.20 el 2026-12-29 19:16

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='profile',
            name='allergies_restrictions',
            field=models.TextField(blank=True, default='', max_length=2000),
        ),
        migrations.AlterField(
            model_name='profile',
            name='routine_notes',
            field=models.TextField(blank=True, default='', max_length=4000),
        ),
    ]
