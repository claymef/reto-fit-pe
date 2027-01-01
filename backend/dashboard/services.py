from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum

from nutrition.models import MealItem
from training.models import ExerciseSession

ZERO = Decimal("0.00")


def exercise_calorie_bonus(profile, exercise_kcal):
    mode = getattr(profile, "exercise_calorie_mode", "FIXED") or "FIXED"
    if mode == "HALF":
        return (exercise_kcal * Decimal("0.5")).quantize(Decimal("1"))
    if mode == "FULL":
        return exercise_kcal.quantize(Decimal("1"))
    return ZERO.quantize(Decimal("1"))


def daily_summary(owner, selected_date):
    start_date = selected_date - timedelta(days=6)
    consumed = MealItem.objects.filter(
        meal__owner=owner, meal__date=selected_date
    ).aggregate(
        kcal=Sum("kcal_total"),
        protein=Sum("protein_total_g"),
        carbohydrate=Sum("carbohydrate_total_g"),
        fat=Sum("fat_total_g"),
        fiber=Sum("fiber_total_g"),
    )
    exercise_kcal = ExerciseSession.objects.filter(
        owner=owner, date=selected_date, estimated_kcal__isnull=False
    ).aggregate(total=Sum("estimated_kcal"))["total"] or ZERO
    profile = getattr(owner, "profile", None)
    base_calorie_goal = profile.daily_calorie_goal_kcal if profile and profile.is_complete else None
    exercise_mode = getattr(profile, "exercise_calorie_mode", "FIXED") or "FIXED"
    exercise_bonus = exercise_calorie_bonus(profile, exercise_kcal)
    effective_calorie_goal = (
        base_calorie_goal + exercise_bonus
        if base_calorie_goal is not None
        else None
    )

    daily_meals = {
        entry["meal__date"]: entry["total"] or ZERO
        for entry in (
            MealItem.objects.filter(
                meal__owner=owner,
                meal__date__range=(start_date, selected_date),
            )
            .values("meal__date")
            .annotate(total=Sum("kcal_total"))
        )
    }
    daily_exercises = {
        entry["date"]: entry["total"] or ZERO
        for entry in (
            ExerciseSession.objects.filter(
                owner=owner,
                date__range=(start_date, selected_date),
                estimated_kcal__isnull=False,
            )
            .values("date")
            .annotate(total=Sum("estimated_kcal"))
        )
    }
    recorded_meal_days = set(
        MealItem.objects.filter(
            meal__owner=owner,
            meal__date__lte=selected_date,
        )
        .values_list("meal__date", flat=True)
        .distinct()
    )
    recorded_exercise_days = set(
        ExerciseSession.objects.filter(owner=owner, date__lte=selected_date)
        .values_list("date", flat=True)
        .distinct()
    )
    active_days = recorded_meal_days | recorded_exercise_days
    streak_start = (
        selected_date
        if selected_date in active_days
        else selected_date - timedelta(days=1)
    )
    streak = 0
    while streak_start - timedelta(days=streak) in active_days:
        streak += 1

    weekly = [
        {
            "date": (start_date + timedelta(days=offset)).isoformat(),
            "consumed_kcal": float(daily_meals.get(start_date + timedelta(days=offset), ZERO)),
            "exercise_kcal": float(daily_exercises.get(start_date + timedelta(days=offset), ZERO)),
            "goal_kcal": float(effective_calorie_goal) if effective_calorie_goal is not None else None,
        }
        for offset in range(7)
    ]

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
        "base_calorie_goal": float(base_calorie_goal) if base_calorie_goal is not None else None,
        "daily_calorie_goal_kcal": float(effective_calorie_goal) if effective_calorie_goal is not None else None,
        "effective_calorie_goal": float(effective_calorie_goal) if effective_calorie_goal is not None else None,
        "exercise_calorie_mode": exercise_mode,
        "exercise_burned_kcal": float(exercise_kcal),
        "exercise_bonus_kcal": float(exercise_bonus),
        "uncompensated_exercise_kcal": float(exercise_kcal - exercise_bonus),
        "net_calories": float(consumed_kcal - exercise_kcal),
        "consumed_kcal": float(consumed_kcal),
        "exercise_kcal": float(exercise_kcal),
        "remaining_kcal": (
            float(effective_calorie_goal - consumed_kcal)
            if effective_calorie_goal is not None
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
        "fiber_g": float(consumed["fiber"] or ZERO),
        "weekly": weekly,
        "active_streak_days": streak,
    }
