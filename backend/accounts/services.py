from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction

ACTIVITY_FACTORS = {
    "sedentario": Decimal("1.2"),
    "ligero": Decimal("1.375"),
    "moderado": Decimal("1.55"),
    "intenso": Decimal("1.725"),
}
CENT = Decimal("0.01")


def _rounded(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def calculate_profile_targets(profile):
    required_fields = (
        "full_name",
        "sex",
        "age",
        "height_cm",
        "current_weight_kg",
        "goal_weight_kg",
        "profession",
        "work_activity_level",
        "gym_days_per_week",
    )
    profile.is_complete = all(
        getattr(profile, field) not in (None, "") for field in required_fields
    )
    if not profile.is_complete:
        for field in (
            "bmr_kcal",
            "base_tdee_kcal",
            "daily_calorie_goal_kcal",
            "protein_goal_g",
            "carbohydrate_goal_g",
            "fat_goal_g",
        ):
            setattr(profile, field, None)
        return

    if profile.work_activity_level not in ACTIVITY_FACTORS:
        raise ValidationError({"work_activity_level": "El nivel laboral no es válido."})

    weight = Decimal(profile.current_weight_kg)
    height = Decimal(profile.height_cm)
    age = Decimal(profile.age)
    sex_constant = Decimal("5") if profile.sex == "hombre" else Decimal("-161")
    bmr = Decimal("10") * weight + Decimal("6.25") * height - Decimal("5") * age
    bmr += sex_constant
    tdee = bmr * ACTIVITY_FACTORS[profile.work_activity_level]
    calorie_goal = max(tdee - Decimal("1100"), Decimal("1500"), bmr)
    protein_goal = Decimal("2.0") * weight
    fat_goal = calorie_goal * Decimal("0.25") / Decimal("9")
    carbohydrate_goal = max(
        Decimal("0"),
        (calorie_goal - protein_goal * Decimal("4") - fat_goal * Decimal("9"))
        / Decimal("4"),
    )

    profile.bmr_kcal = _rounded(bmr)
    profile.base_tdee_kcal = _rounded(tdee)
    profile.daily_calorie_goal_kcal = _rounded(calorie_goal)
    profile.protein_goal_g = _rounded(protein_goal)
    profile.carbohydrate_goal_g = _rounded(carbohydrate_goal)
    profile.fat_goal_g = _rounded(fat_goal)


@transaction.atomic
def update_profile(profile, data):
    for field, value in data.items():
        setattr(profile, field, value)
    calculate_profile_targets(profile)
    profile.full_clean()
    profile.save()
    return profile
