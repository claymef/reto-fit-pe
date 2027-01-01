from datetime import date, timedelta
from decimal import Decimal

from nutrition.models import MealItem

WEEK_KCAL = Decimal("7700")
EMA_ALPHA = 0.2
MAX_PROJECTION_DAYS = 730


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
    from django.utils import timezone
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
    if meal_days >= 5:
        total_kcal = sum(float(item.kcal_total) for item in meal_items)
        avg_consumed = total_kcal / meal_days
        reference = base_tdee if base_tdee is not None else base_goal
        if reference is not None:
            avg_deficit = reference - avg_consumed
            caloric_implied = round(avg_deficit / float(WEEK_KCAL) * 7, 3)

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
    }
