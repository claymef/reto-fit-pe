from decimal import Decimal

from django.db.models import Sum

from nutrition.models import MealItem
from training.models import ExerciseSession

ZERO = Decimal("0.00")


def daily_summary(owner, selected_date):
    consumed = MealItem.objects.filter(
        meal__owner=owner, meal__date=selected_date
    ).aggregate(
        kcal=Sum("kcal_total"),
        protein=Sum("protein_total_g"),
        carbohydrate=Sum("carbohydrate_total_g"),
        fat=Sum("fat_total_g"),
    )
    exercise_kcal = ExerciseSession.objects.filter(
        owner=owner, date=selected_date, estimated_kcal__isnull=False
    ).aggregate(total=Sum("estimated_kcal"))["total"] or ZERO
    profile = getattr(owner, "profile", None)
    calorie_goal = profile.daily_calorie_goal_kcal if profile and profile.is_complete else None

    def macro_summary(goal, consumed_value):
        value = consumed_value or ZERO
        return {
            "goal_g": float(goal) if goal is not None else None,
            "consumed_g": float(value),
            "remaining_g": float(goal - value) if goal is not None else None,
        }

    consumed_kcal = consumed["kcal"] or ZERO
    return {
        "date": selected_date.isoformat(),
        "bmr_kcal": float(profile.bmr_kcal) if profile and profile.is_complete else None,
        "base_tdee_kcal": float(profile.base_tdee_kcal) if profile and profile.is_complete else None,
        "daily_calorie_goal_kcal": float(calorie_goal) if calorie_goal is not None else None,
        "consumed_kcal": float(consumed_kcal),
        "exercise_kcal": float(exercise_kcal),
        "remaining_kcal": (
            float(calorie_goal + exercise_kcal - consumed_kcal)
            if calorie_goal is not None
            else None
        ),
        "protein": macro_summary(
            profile.protein_goal_g if profile and profile.is_complete else None,
            consumed["protein"],
        ),
        "carbohydrate": macro_summary(
            profile.carbohydrate_goal_g if profile and profile.is_complete else None,
            consumed["carbohydrate"],
        ),
        "fat": macro_summary(
            profile.fat_goal_g if profile and profile.is_complete else None,
            consumed["fat"],
        ),
    }
