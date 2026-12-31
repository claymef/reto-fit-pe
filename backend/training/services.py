from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction

from training.models import ExerciseSession, StrengthExercise, StrengthSet

LB_TO_KG = Decimal("0.453592")
HUNDREDTH = Decimal("0.01")
STRENGTH_MET = {
    ExerciseSession.Intensity.LIGHT: Decimal("3.5"),
    ExerciseSession.Intensity.MODERATE: Decimal("5.0"),
    ExerciseSession.Intensity.VIGOROUS: Decimal("6.0"),
}
CARDIO_MET = {
    ExerciseSession.CardioActivity.WALKING: Decimal("3.5"),
    ExerciseSession.CardioActivity.ELLIPTICAL: Decimal("5.0"),
    ExerciseSession.CardioActivity.CYCLING: Decimal("6.0"),
    ExerciseSession.CardioActivity.RUNNING: Decimal("8.0"),
    ExerciseSession.CardioActivity.JUMP_ROPE: Decimal("10.0"),
}
CARDIO_INTENSITY_SCALE = {
    ExerciseSession.Intensity.LIGHT: Decimal("0.75"),
    ExerciseSession.Intensity.MODERATE: Decimal("1.0"),
    ExerciseSession.Intensity.VIGOROUS: Decimal("1.25"),
}


def _as_decimal(value):
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _normalize_strength_weights(exercises, weight_unit):
    for exercise in exercises:
        for exercise_set in exercise["sets"]:
            entered_weight = exercise_set.get("weight")
            stored_weight = exercise_set.get("weight_kg")
            if entered_weight is not None and stored_weight is not None:
                raise ValidationError(
                    {"strength_exercises": "Envía el peso una sola vez por serie."}
                )
            if entered_weight is not None:
                stored_weight = _as_decimal(entered_weight)
                if weight_unit == ExerciseSession.WeightUnit.LB:
                    stored_weight *= LB_TO_KG
                exercise_set.pop("weight", None)
            if stored_weight is None:
                raise ValidationError(
                    {"strength_exercises": "Indica el peso usado en cada serie."}
                )
            exercise_set["weight_kg"] = _as_decimal(stored_weight).quantize(
                HUNDREDTH, rounding=ROUND_HALF_UP
            )


def _validate_details(kind, data, existing=None):
    exercises = data.get("strength_exercises")
    duration = data.get("duration_minutes")
    if kind == ExerciseSession.Kind.CARDIO:
        if duration is None and existing is not None and existing.kind == kind:
            duration = existing.duration_minutes
        if duration is None or duration <= 0:
            raise ValidationError(
                {"duration_minutes": "La duración del cardio es obligatoria."}
            )
        if exercises:
            raise ValidationError(
                {"strength_exercises": "El cardio no puede incluir ejercicios de fuerza."}
            )
        return _as_decimal(duration), []

    if exercises is None:
        if existing is None or existing.kind != kind:
            raise ValidationError(
                {"strength_exercises": "Agrega ejercicios y series para esta sesión."}
            )
        exercises = [
            {
                "exercise_name": exercise.exercise_name,
                "sets": [
                    {
                        "sets": exercise_set.sets,
                        "repetitions": exercise_set.repetitions,
                        "weight_kg": exercise_set.weight_kg,
                    }
                    for exercise_set in exercise.sets.all()
                ],
            }
            for exercise in existing.strength_exercises.prefetch_related("sets")
        ]
    if not exercises:
        raise ValidationError(
            {"strength_exercises": "Agrega al menos un ejercicio con sus series."}
        )
    for exercise in exercises:
        if not exercise["exercise_name"].strip() or not exercise["sets"]:
            raise ValidationError(
                {"strength_exercises": "Cada ejercicio requiere nombre y al menos una serie."}
            )
        for exercise_set in exercise["sets"]:
            weight = exercise_set.get("weight_kg")
            if (
                exercise_set["sets"] < 1
                or exercise_set["repetitions"] < 1
                or weight is None
                or weight < 0
            ):
                raise ValidationError(
                    {"strength_exercises": "Series y repeticiones deben ser positivas; el peso no puede ser negativo."}
                )
    if duration is None and existing is not None and existing.kind == kind:
        duration = existing.duration_minutes
    return (
        _as_decimal(duration) if duration is not None else None,
        exercises,
    )


def _strength_duration(exercises):
    return sum(
        (
            Decimal(exercise_set["sets"])
            * (Decimal("1.8") + Decimal("0.06") * Decimal(exercise_set["repetitions"]))
            for exercise in exercises
            for exercise_set in exercise["sets"]
        ),
        Decimal("0"),
    ).quantize(HUNDREDTH, rounding=ROUND_HALF_UP)


def _estimate_calories(owner, kind, intensity, duration, exercises, cardio_activity):
    body_weight = (
        owner.profile.current_weight_kg
        if hasattr(owner, "profile") and owner.profile.current_weight_kg is not None
        else None
    )
    if body_weight is None:
        raise ValidationError(
            {"estimated_kcal": "Completa tu peso actual en el perfil para estimar las calorías automáticamente."}
        )
    body_weight = _as_decimal(body_weight)

    if kind == ExerciseSession.Kind.CARDIO:
        if cardio_activity not in CARDIO_MET:
            raise ValidationError(
                {"cardio_activity": "Selecciona una actividad de cardio para estimar las calorías."}
            )
        met = CARDIO_MET[cardio_activity] * CARDIO_INTENSITY_SCALE[intensity]
    else:
        met = STRENGTH_MET[intensity]
        heaviest_load = max(
            (
                _as_decimal(exercise_set["weight_kg"])
                for exercise in exercises
                for exercise_set in exercise["sets"]
            ),
            default=Decimal("0"),
        )
        if heaviest_load >= body_weight * Decimal("0.5"):
            met += Decimal("0.4")

    return (
        met * Decimal("3.5") * body_weight / Decimal("200") * duration
    ).quantize(HUNDREDTH, rounding=ROUND_HALF_UP)


def _manual_calories(data, session):
    mode = data.get("calorie_mode")
    if mode == "automatic" or (
        "estimated_kcal" in data and data["estimated_kcal"] is None
    ):
        return False
    if mode == "manual" and data.get("estimated_kcal") is not None:
        return True
    if data.get("estimated_kcal") is not None:
        return True
    if session is not None:
        return session.estimated_kcal_is_manual
    return False


@transaction.atomic
def save_exercise(owner, data, session=None):
    kind = data.get("kind", session.kind if session else None)
    if kind not in ExerciseSession.Kind.values:
        raise ValidationError({"kind": "El tipo de ejercicio no es válido."})

    weight_unit = data.get(
        "weight_unit", session.weight_unit if session else ExerciseSession.WeightUnit.KG
    )
    intensity = data.get(
        "intensity", session.intensity if session else ExerciseSession.Intensity.MODERATE
    )
    cardio_activity = data.get(
        "cardio_activity",
        session.cardio_activity if session and kind == ExerciseSession.Kind.CARDIO else "",
    )
    if weight_unit not in ExerciseSession.WeightUnit.values:
        raise ValidationError({"weight_unit": "La unidad de peso no es válida."})
    if intensity not in ExerciseSession.Intensity.values:
        raise ValidationError({"intensity": "La intensidad no es válida."})
    if cardio_activity not in ExerciseSession.CardioActivity.values and cardio_activity != "":
        raise ValidationError({"cardio_activity": "La actividad de cardio no es válida."})

    if data.get("strength_exercises") is not None:
        _normalize_strength_weights(data["strength_exercises"], weight_unit)
    duration, strength_exercises = _validate_details(kind, data, session)
    if kind == ExerciseSession.Kind.STRENGTH and duration is None:
        duration = _strength_duration(strength_exercises)

    manual_calories = _manual_calories(data, session)
    if manual_calories:
        estimated_kcal = data.get(
            "estimated_kcal", session.estimated_kcal if session else None
        )
        if estimated_kcal is None:
            manual_calories = False
    if not manual_calories:
        estimated_kcal = _estimate_calories(
            owner, kind, intensity, duration, strength_exercises, cardio_activity
        )

    if session is None:
        session = ExerciseSession(owner=owner)
    if "date" in data:
        session.date = data["date"]
    session.kind = kind
    session.weight_unit = weight_unit
    session.intensity = intensity
    session.cardio_activity = (
        cardio_activity if kind == ExerciseSession.Kind.CARDIO else ""
    )
    session.duration_minutes = duration
    session.estimated_kcal = estimated_kcal
    session.estimated_kcal_is_manual = manual_calories
    session.save()

    if kind == ExerciseSession.Kind.STRENGTH:
        StrengthExercise.objects.filter(session=session).delete()
        for exercise_data in strength_exercises:
            exercise = StrengthExercise.objects.create(
                session=session, exercise_name=exercise_data["exercise_name"].strip()
            )
            StrengthSet.objects.bulk_create(
                [
                    StrengthSet(
                        exercise=exercise,
                        sets=exercise_set["sets"],
                        repetitions=exercise_set["repetitions"],
                        weight_kg=exercise_set["weight_kg"],
                    )
                    for exercise_set in exercise_data["sets"]
                ]
            )
    else:
        StrengthExercise.objects.filter(session=session).delete()
    return session
