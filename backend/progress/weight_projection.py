from datetime import date, timedelta
from decimal import Decimal
from math import ceil

from django.db.models import Sum
from django.utils import timezone

from dashboard.services import exercise_calorie_bonus
from nutrition.models import MealItem
from training.models import ExerciseSession

WEEK_KCAL = Decimal("7700")
EMA_ALPHA = 0.2
MAX_PROJECTION_DAYS = 730
DEFAULT_LOSS_DEFICIT_KCAL = Decimal("550")
DEFAULT_GAIN_SURPLUS_KCAL = Decimal("275")


def consolidate_daily_weights(weigh_ins):
    by_date = {}
    for weigh_in in weigh_ins:
        measurement_date = getattr(weigh_in, "measurement_date", None)
        weight = getattr(weigh_in, "weight_kg", None)
        if measurement_date is None or weight is None:
            continue
        by_date.setdefault(measurement_date, []).append(float(weight))
    return [
        (day, sum(weights) / len(weights))
        for day, weights in sorted(by_date.items())
    ]


def interpolate_daily_weights(daily_weights):
    if not daily_weights:
        return []
    result = []
    for index, (day, weight) in enumerate(daily_weights):
        if index == 0:
            continue
        previous_day, previous_weight = daily_weights[index - 1]
        span = (day - previous_day).days
        if span <= 0:
            continue
        for offset in range(span + 1):
            if previous_day + timedelta(days=offset) < day or offset == span:
                ratio = offset / span
                interpolated = previous_weight + (weight - previous_weight) * ratio
                is_real = offset == span
                if offset == 0:
                    continue
                result.append({
                    "date": previous_day + timedelta(days=offset),
                    "weight": interpolated,
                    "is_interpolated": not is_real,
                    "is_real": is_real,
                })
    if daily_weights:
        first_day, first_weight = daily_weights[0]
        result.insert(0, {
            "date": first_day,
            "weight": first_weight,
            "is_interpolated": False,
            "is_real": True,
        })
    return sorted(result, key=lambda point: point["date"])


def calculate_ema(points, alpha=EMA_ALPHA):
    ema = None
    result = []
    for point in points:
        weight = point["weight"]
        ema = weight if ema is None else (alpha * weight + (1 - alpha) * ema)
        result.append({
            "date": point["date"].isoformat(),
            "weight": round(weight, 4),
            "trend_weight": round(ema, 4),
            "is_interpolated": point["is_interpolated"],
            "is_real": point["is_real"],
        })
    return result


def linear_regression(values):
    if len(values) < 2:
        return None
    xs = [float(item[0]) for item in values]
    ys = [float(item[1]) for item in values]
    mean_x = sum(xs) / len(xs)
    mean_y = sum(ys) / len(ys)
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0:
        return None
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denominator
    intercept = mean_y - slope * mean_x
    return {"slope": slope, "intercept": intercept}


def iso_date(day):
    return day.isoformat()


def _safe_target_date(today, days):
    if days is None or days > (date.max - today).days:
        return None
    return iso_date(today + timedelta(days=days))


def calculate_days_to_goal(current_weight, target_weight, daily_deficit, direction):
    if current_weight is None or target_weight is None or direction not in (-1, 1):
        return None
    remaining = (
        float(current_weight) - float(target_weight)
        if direction < 0
        else float(target_weight) - float(current_weight)
    )
    if remaining <= 0:
        return 0
    aligned = (direction < 0 and daily_deficit > 0) or (
        direction > 0 and daily_deficit < 0
    )
    if not aligned:
        return None
    return ceil(remaining * float(WEEK_KCAL) / abs(float(daily_deficit)))


def build_execution_forecast(
    owner,
    profile,
    current_weight,
    target_weight,
    *,
    today=None,
    goal_direction=None,
):
    today = today or timezone.localdate()
    start_day = today - timedelta(days=13)
    meal_totals = {
        row["meal__date"]: row["consumed"] or Decimal("0")
        for row in (
            MealItem.objects.filter(
                meal__owner=owner,
                meal__date__range=(start_day, today),
                kcal_total__isnull=False,
            )
            .values("meal__date")
            .annotate(consumed=Sum("kcal_total"))
        )
    }
    logged_days = sorted(meal_totals)
    exercise_totals = {
        row["date"]: row["burned"] or Decimal("0")
        for row in (
            ExerciseSession.objects.filter(
                owner=owner,
                date__range=(start_day, today),
                estimated_kcal__isnull=False,
            )
            .values("date")
            .annotate(burned=Sum("estimated_kcal"))
        )
    }
    avg_consumed = (
        sum(meal_totals.values(), Decimal("0")) / len(logged_days)
        if logged_days
        else None
    )
    avg_exercise = (
        sum(
            (exercise_totals.get(day, Decimal("0")) for day in logged_days),
            Decimal("0"),
        )
        / len(logged_days)
        if logged_days
        else None
    )

    planned_intake = getattr(profile, "daily_calorie_goal_kcal", None)
    tdee = getattr(profile, "base_tdee_kcal", None)
    planned_deficit = Decimal("0")
    if goal_direction in (-1, 1):
        if planned_intake is not None and tdee is not None:
            energy_difference = Decimal(str(tdee)) - Decimal(str(planned_intake))
            if goal_direction < 0 and energy_difference > 0:
                planned_deficit = energy_difference
            elif goal_direction > 0 and energy_difference < 0:
                planned_deficit = energy_difference
            else:
                planned_deficit = (
                    DEFAULT_LOSS_DEFICIT_KCAL
                    if goal_direction < 0
                    else -DEFAULT_GAIN_SURPLUS_KCAL
                )
        else:
            planned_deficit = (
                DEFAULT_LOSS_DEFICIT_KCAL
                if goal_direction < 0
                else -DEFAULT_GAIN_SURPLUS_KCAL
            )
    intake_variance = (
        Decimal(planned_intake) - avg_consumed
        if planned_intake is not None and avg_consumed is not None
        else None
    )
    exercise_mode = getattr(profile, "exercise_calorie_mode", "FIXED") or "FIXED"
    uncompensated_exercise = (
        sum(
            (
                exercise_totals.get(day, Decimal("0"))
                - exercise_calorie_bonus(
                    profile, exercise_totals.get(day, Decimal("0"))
                )
                for day in logged_days
            ),
            Decimal("0"),
        ) / len(logged_days)
        if avg_exercise is not None
        else None
    )

    # The planned deficit is signed: positive means weight loss; negative means
    # a planned surplus. Only exercise calories not already returned as a meal
    # goal bonus are added, preventing HALF/FULL modes from double-counting them.
    effective_deficit = (
        planned_deficit + intake_variance + uncompensated_exercise
        if intake_variance is not None and uncompensated_exercise is not None
        else None
    )
    planned_weekly_rate = float(
        -planned_deficit * Decimal("7") / WEEK_KCAL
    )
    real_weekly_rate = (
        float(-effective_deficit * Decimal("7") / WEEK_KCAL)
        if effective_deficit is not None
        else None
    )

    reached = False
    if current_weight is not None and target_weight is not None:
        difference = float(target_weight) - float(current_weight)
        direction = goal_direction
        reached = (
            abs(difference) <= 0.01
            or (direction == -1 and difference >= -0.01)
            or (direction == 1 and difference <= 0.01)
        )

    message = None
    planned_days = None
    real_days = None
    days_saved_or_added = None
    if reached:
        status = "goal_reached"
        trend_label = "goal_reached"
        planned_days = 0
        real_days = 0
        days_saved_or_added = 0
        pace_status = "sustainable"
        pace_note = "Tu peso actual ya alcanzó la meta."
    elif len(logged_days) < 3:
        status = "insufficient_logs"
        trend_label = "insufficient_logs"
        message = "Registra comidas en al menos 3 días de los últimos 14 para estimar tu ritmo real."
        pace_status = "insufficient_logs"
        pace_note = "Aún faltan registros de comida para evaluar tu ritmo y su sostenibilidad."
    elif (
        current_weight is None
        or target_weight is None
        or goal_direction not in (-1, 1)
        or planned_intake is None
        or effective_deficit is None
    ):
        status = "insufficient_data"
        trend_label = "insufficient_logs"
        message = "Completa tu peso actual y tu peso meta para estimar el tiempo restante."
        pace_status = "maintenance_or_surplus"
        pace_note = "Completa tu perfil para evaluar el ritmo hacia tu meta."
    else:
        status = "available"
        planned_days = calculate_days_to_goal(
            current_weight, target_weight, planned_deficit, goal_direction
        )
        real_days = calculate_days_to_goal(
            current_weight, target_weight, effective_deficit or Decimal("0"), goal_direction
        )
        is_moving_toward_goal = real_days is not None
        if planned_days is not None and real_days is not None:
            days_saved_or_added = planned_days - real_days
            if days_saved_or_added == 0:
                trend_label = "on_plan"
            elif days_saved_or_added > 0:
                trend_label = "faster"
            else:
                trend_label = "slower"
        else:
            trend_label = "moving_away"

        minimum_intake = max(
            Decimal("1200"),
            Decimal(str(getattr(profile, "bmr_kcal", None) or Decimal("0"))),
        )
        weight_loss_rate = (
            max(0, -real_weekly_rate)
            if real_weekly_rate is not None
            else 0
        )
        if (
            avg_consumed is not None and avg_consumed < minimum_intake
        ) or weight_loss_rate > 1:
            pace_status = "aggressive_warning"
            pace_note = (
                "Este ritmo puede aumentar la fatiga y la pérdida muscular. "
                "Mantén un déficit sostenible y consulta a un profesional de salud."
            )
        elif (
            goal_direction < 0
            and is_moving_toward_goal
            and Decimal("0.25") <= Decimal(str(weight_loss_rate)) <= Decimal("1")
        ):
            pace_status = "sustainable"
            pace_note = "Tu ritmo estimado está dentro de un rango sostenible."
        else:
            pace_status = "maintenance_or_surplus"
            pace_note = "El balance estimado no acerca tu peso a la meta con un ritmo de pérdida sostenible."

    planned_target_date = (
        today.isoformat()
        if reached
        else None
        if trend_label == "moving_away"
        else _safe_target_date(today, planned_days)
    )
    real_target_date = (
        today.isoformat()
        if reached
        else _safe_target_date(today, real_days)
    )

    execution_series = []
    if current_weight is not None and target_weight is not None and reached:
        execution_series = [{"date": today.isoformat(), "weight": round(float(current_weight), 3)}]
    elif real_days is not None and effective_deficit is not None:
        daily_change = -float(effective_deficit) / float(WEEK_KCAL)
        series_days = min(real_days, MAX_PROJECTION_DAYS)
        for offset in range(series_days + 1):
            weight = float(current_weight) + daily_change * offset
            if offset == real_days:
                weight = float(target_weight)
            execution_series.append({
                "date": (today + timedelta(days=offset)).isoformat(),
                "weight": round(weight, 3),
            })

    return {
        "status": status,
        "message": message,
        "avg_consumed_kcal": round(float(avg_consumed), 1) if avg_consumed is not None else None,
        "avg_exercise_kcal": round(float(avg_exercise), 1) if avg_exercise is not None else None,
        "planned_daily_intake_kcal": round(float(planned_intake), 1) if planned_intake is not None else None,
        "planned_daily_deficit_kcal": round(float(planned_deficit), 1),
        "intake_variance_kcal": round(float(intake_variance), 1) if intake_variance is not None else None,
        "uncompensated_exercise_kcal_avg": round(float(uncompensated_exercise), 1) if uncompensated_exercise is not None else None,
        "effective_daily_deficit_kcal": round(float(effective_deficit), 1) if effective_deficit is not None else None,
        "exercise_calorie_mode": exercise_mode,
        "current_weight_kg": round(float(current_weight), 2) if current_weight is not None else None,
        "target_weight_kg": round(float(target_weight), 2) if target_weight is not None else None,
        "goal_direction": goal_direction,
        "bmr_kcal": round(float(getattr(profile, "bmr_kcal", None)), 1)
        if getattr(profile, "bmr_kcal", None) is not None
        else None,
        "planned_days_to_goal": planned_days,
        "planned_months_to_goal": round(planned_days / 30.4375, 1) if planned_days is not None else None,
        "planned_target_date": planned_target_date,
        "planned_weekly_rate_kg": round(planned_weekly_rate, 3),
        "real_execution_days_to_goal": real_days,
        "real_execution_months_to_goal": round(real_days / 30.4375, 1) if real_days is not None else None,
        "real_execution_target_date": real_target_date,
        "real_execution_weekly_rate_kg": round(real_weekly_rate, 3) if real_weekly_rate is not None else None,
        "days_saved_or_added": days_saved_or_added,
        "trend_label": trend_label,
        "pace_health_status": pace_status,
        "pace_health_note": pace_note,
        "execution_projection_series": execution_series,
        "projection_horizon_exceeded": real_days is not None and real_days > MAX_PROJECTION_DAYS,
    }


def build_weight_projection(owner, profile, weigh_ins):
    daily_weights = consolidate_daily_weights(weigh_ins)
    profile_initial = float(profile.current_weight_kg or 0) if getattr(profile, "current_weight_kg", None) is not None else None
    if daily_weights:
        start_weight = daily_weights[0][1]
        t0 = daily_weights[0][0]
        real_start_date = t0
    else:
        start_weight = profile_initial
        t0 = None
        real_start_date = None

    target = float(profile.goal_weight_kg) if getattr(profile, "goal_weight_kg", None) is not None else None
    goal_direction = (
        -1 if target is not None and start_weight is not None and target < start_weight
        else 1 if target is not None and start_weight is not None and target > start_weight
        else 0
    )
    execution_forecast = build_execution_forecast(
        owner,
        profile,
        profile_initial if profile_initial is not None else (
            daily_weights[-1][1] if daily_weights else None
        ),
        target,
        goal_direction=goal_direction,
    )
    interpolated = interpolate_daily_weights(daily_weights)
    trend_series = calculate_ema(interpolated)
    real_points = [
        {"date": iso_date(point["date"]), "weight": round(point["weight"], 2), "is_real": True}
        for point in interpolated
        if point["is_real"]
    ]

    if target is None or start_weight is None:
        return {
            "status": "insufficient_data",
            "message": "Registra tu peso actual y una meta para comenzar la estimación.",
            "start_weight_kg": round(start_weight, 2) if start_weight is not None else None,
            "current_weight_kg": profile_initial,
            "current_trend_weight_kg": None,
            "target_weight_kg": target,
            "ideal_weekly_rate_kg": None,
            "real_weekly_rate_kg": None,
            "current_gap_kg": None,
            "ideal_target_date": None,
            "projected_target_date": None,
            "days_difference": None,
            "caloric_implied_weekly_rate_kg": None,
            "ideal_rate_source": "default",
            "real_points": real_points,
            "interpolated_and_trend_series": trend_series,
            "ideal_series": [],
            "extrapolation_series": [],
            "horizon_exceeded": False,
            "execution_forecast": execution_forecast,
        }

    is_loss = target < start_weight
    is_gain = target > start_weight
    base_tdee = float(profile.base_tdee_kcal) if getattr(profile, "base_tdee_kcal", None) is not None else None
    base_goal = float(profile.daily_calorie_goal_kcal) if getattr(profile, "daily_calorie_goal_kcal", None) is not None else None
    ideal_weekly = None
    ideal_rate_source = "default"
    if is_loss:
        deficit = (base_tdee - base_goal) if base_tdee is not None and base_goal is not None else 0
        if deficit > 0:
            ideal_weekly = -float(deficit) * 7 / float(WEEK_KCAL)
            ideal_rate_source = "planned_deficit"
        else:
            ideal_weekly = -0.5
    elif is_gain:
        surplus = (base_goal - base_tdee) if base_tdee is not None and base_goal is not None else 0
        if surplus > 0:
            ideal_weekly = float(surplus) * 7 / float(WEEK_KCAL)
            ideal_rate_source = "planned_surplus"
        else:
            ideal_weekly = 0.25
    else:
        ideal_weekly = 0.0
        ideal_rate_source = "maintain"

    ideal_daily = ideal_weekly / 7
    today = timezone.localdate()

    ideal_target_date = None
    ideal_series = []
    if ideal_daily != 0:
        ideal_span = min(MAX_PROJECTION_DAYS, max(0, round(abs(target - start_weight) / abs(ideal_daily))))
        ideal_target_date = t0 + timedelta(days=ideal_span) if t0 is not None else today + timedelta(days=ideal_span)
        if t0 is not None:
            for offset in range(ideal_span + 1):
                if offset > MAX_PROJECTION_DAYS:
                    break
                weight = start_weight + ideal_daily * offset
                if (is_loss and weight < target) or (is_gain and weight > target):
                    weight = target
                ideal_series.append({"date": iso_date(t0 + timedelta(days=offset)), "weight": round(weight, 3)})

    insufficient = len(daily_weights) < 3 or (
        daily_weights[-1][0] - daily_weights[0][0]
    ).days < 7

    current_trend = trend_series[-1]["trend_weight"] if trend_series else profile_initial
    if insufficient:
        return {
            "status": "insufficient_data",
            "message": "Registra al menos 3 pesajes separados por 7 días para obtener una proyección.",
            "start_weight_kg": round(start_weight, 2),
            "current_weight_kg": round(profile_initial, 2) if profile_initial is not None else None,
            "current_trend_weight_kg": round(current_trend, 2) if current_trend is not None else None,
            "target_weight_kg": round(target, 2),
            "ideal_weekly_rate_kg": round(ideal_weekly, 3),
            "real_weekly_rate_kg": None,
            "current_gap_kg": None,
            "ideal_target_date": iso_date(ideal_target_date) if ideal_target_date else None,
            "projected_target_date": None,
            "days_difference": None,
            "caloric_implied_weekly_rate_kg": None,
            "ideal_rate_source": ideal_rate_source,
            "real_points": real_points,
            "interpolated_and_trend_series": trend_series,
            "ideal_series": ideal_series,
            "extrapolation_series": [],
            "horizon_exceeded": False,
            "execution_forecast": execution_forecast,
        }

    if is_loss:
        goal_reached = current_trend <= target
    elif is_gain:
        goal_reached = current_trend >= target
    else:
        goal_reached = abs(current_trend - target) <= 0.01
    if goal_reached:
        return {
            "status": "goal_reached",
            "message": "Tu tendencia actual ya alcanzó el peso meta.",
            "start_weight_kg": round(start_weight, 2),
            "current_weight_kg": round(profile_initial, 2) if profile_initial is not None else None,
            "current_trend_weight_kg": round(current_trend, 2),
            "target_weight_kg": round(target, 2),
            "ideal_weekly_rate_kg": round(ideal_weekly, 3),
            "real_weekly_rate_kg": None,
            "current_gap_kg": None,
            "ideal_target_date": iso_date(ideal_target_date) if ideal_target_date else None,
            "projected_target_date": None,
            "days_difference": None,
            "caloric_implied_weekly_rate_kg": None,
            "ideal_rate_source": ideal_rate_source,
            "real_points": real_points,
            "interpolated_and_trend_series": trend_series,
            "ideal_series": ideal_series,
            "extrapolation_series": [],
            "horizon_exceeded": False,
            "execution_forecast": execution_forecast,
        }

    recent = trend_series[-28:]
    if len(recent) >= 3:
        anchor = recent[0]
        anchor_date = date.fromisoformat(anchor["date"])
        regression_points = [
            ((date.fromisoformat(item["date"]) - anchor_date).days, item["trend_weight"])
            for item in recent
        ]
        regression = linear_regression(regression_points)
    else:
        regression = None
    real_slope = regression["slope"] if regression else 0.0
    real_weekly = real_slope * 7

    stalled = (
        is_loss and real_slope >= -0.005
    ) or (
        is_gain and real_slope <= 0.005
    )
    if stalled:
        return {
            "status": "stalled_or_opposite",
            "message": "El ritmo actual está en mantenimiento o en dirección opuesta a tu meta.",
            "start_weight_kg": round(start_weight, 2),
            "current_weight_kg": round(profile_initial, 2) if profile_initial is not None else None,
            "current_trend_weight_kg": round(current_trend, 2),
            "target_weight_kg": round(target, 2),
            "ideal_weekly_rate_kg": round(ideal_weekly, 3),
            "real_weekly_rate_kg": round(real_weekly, 3),
            "current_gap_kg": None,
            "ideal_target_date": iso_date(ideal_target_date) if ideal_target_date else None,
            "projected_target_date": None,
            "days_difference": None,
            "caloric_implied_weekly_rate_kg": None,
            "ideal_rate_source": ideal_rate_source,
            "real_points": real_points,
            "interpolated_and_trend_series": trend_series,
            "ideal_series": ideal_series,
            "extrapolation_series": [],
            "horizon_exceeded": False,
            "execution_forecast": execution_forecast,
        }

    if real_slope == 0:
        days_to_target = MAX_PROJECTION_DAYS + 1
    else:
        days_to_target = max(1, round((target - current_trend) / real_slope))
    horizon_exceeded = days_to_target > MAX_PROJECTION_DAYS
    projected_span = min(MAX_PROJECTION_DAYS, max(0, days_to_target))
    projected_date = today + timedelta(days=projected_span)
    extrapolation = []
    for offset in range(0, projected_span + 1, max(1, projected_span // 30 or 1)):
        weight = current_trend + real_slope * offset
        if (is_loss and weight <= target) or (is_gain and weight >= target):
            weight = target
        extrapolation.append({"date": iso_date(today + timedelta(days=offset)), "weight": round(weight, 3)})
    if not extrapolation or extrapolation[-1]["date"] != iso_date(projected_date):
        extrapolation.append({"date": iso_date(projected_date), "weight": round(target, 3)})

    if is_loss:
        status = "faster_than_ideal" if real_weekly < ideal_weekly * 1.15 else (
            "slower_than_ideal" if real_weekly > ideal_weekly * 0.85 else "on_track"
        )
    else:
        status = "faster_than_ideal" if real_weekly > ideal_weekly * 1.15 else (
            "slower_than_ideal" if real_weekly < ideal_weekly * 0.85 else "on_track"
        )

    ideal_today = None
    if ideal_daily != 0 and t0 is not None:
        elapsed = (today - t0).days
        ideal_today = start_weight + ideal_daily * elapsed
        if (is_loss and ideal_today < target) or (is_gain and ideal_today > target):
            ideal_today = target
    current_gap = round(current_trend - (ideal_today if ideal_today is not None else start_weight), 2)

    days_difference = None
    if ideal_target_date is not None:
        days_difference = (projected_date - ideal_target_date).days

    caloric_implied = None
    last14_start = today - timedelta(days=13)
    meal_items = MealItem.objects.filter(
        meal__owner=owner,
        meal__date__gte=last14_start,
        meal__date__lte=today,
    )
    meal_days = meal_items.values("meal__date").distinct().count()
    caloric_implied = None
    if meal_days >= 5:
        avg_consumed = execution_forecast["avg_consumed_kcal"]
        reference = base_tdee if base_tdee is not None else base_goal
        if avg_consumed is not None and reference is not None:
            caloric_implied = round((reference - avg_consumed) / 7700 * 7, 3)

    return {
        "status": status,
        "message": "Tu ritmo real excede el horizonte de 730 días." if horizon_exceeded else None,
        "start_weight_kg": round(start_weight, 2),
        "current_weight_kg": round(profile_initial, 2) if profile_initial is not None else None,
        "current_trend_weight_kg": round(current_trend, 2),
        "target_weight_kg": round(target, 2),
        "ideal_weekly_rate_kg": round(ideal_weekly, 3),
        "real_weekly_rate_kg": round(real_weekly, 3),
        "current_gap_kg": current_gap,
        "ideal_target_date": iso_date(ideal_target_date) if ideal_target_date else None,
        "projected_target_date": iso_date(projected_date),
        "days_difference": days_difference,
        "caloric_implied_weekly_rate_kg": caloric_implied,
        "ideal_rate_source": ideal_rate_source,
        "real_points": real_points,
        "interpolated_and_trend_series": trend_series,
        "ideal_series": ideal_series,
        "extrapolation_series": extrapolation,
        "horizon_exceeded": horizon_exceeded,
        "execution_forecast": execution_forecast,
    }
