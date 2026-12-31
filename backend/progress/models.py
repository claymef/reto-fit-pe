from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class WeighIn(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="weigh_ins",
    )
    measurement_date = models.DateField()
    weight_kg = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[
            MinValueValidator(Decimal("25")),
            MaxValueValidator(Decimal("500")),
        ],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["measurement_date", "created_at", "id"]

    def __str__(self):
        return f"{self.measurement_date}: {self.weight_kg} kg"
