from datetime import date as Date
from decimal import Decimal
from typing import Literal

from django.core.exceptions import ValidationError
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Field, Router, Schema

from training.models import ExerciseSession
from training.services import save_exercise

router = Router()


class StrengthSetIn(Schema):
    sets: int = Field(..., ge=1, le=100)
    repetitions: int = Field(..., ge=1, le=1000)
    weight: Decimal | None = Field(None, ge=0, le=2000)
    weight_kg: Decimal | None = Field(None, ge=0, le=2000)


class StrengthExerciseIn(Schema):
    exercise_name: str = Field(..., min_length=1, max_length=120)
    sets: list[StrengthSetIn] = Field(..., min_length=1, max_length=30)


class ExerciseCreateIn(Schema):
    date: Date
    kind: Literal["fuerza", "cardio"]
    estimated_kcal: Decimal | None = Field(None, ge=0, le=10000)
    calorie_mode: Literal["automatic", "manual"] | None = None
    weight_unit: Literal["kg", "lb"] | None = None
    intensity: Literal["light", "moderate", "vigorous"] | None = None
    cardio_activity: Literal[
        "walking", "elliptical", "cycling", "running", "jump_rope"
    ] | None = None
    strength_exercises: list[StrengthExerciseIn] | None = Field(None, max_length=30)
    duration_minutes: Decimal | None = Field(None, ge=0.1, le=1440)


class ExercisePatchIn(Schema):
    date: Date | None = None
    kind: Literal["fuerza", "cardio"] | None = None
    estimated_kcal: Decimal | None = Field(None, ge=0, le=10000)
    calorie_mode: Literal["automatic", "manual"] | None = None
    weight_unit: Literal["kg", "lb"] | None = None
    intensity: Literal["light", "moderate", "vigorous"] | None = None
    cardio_activity: Literal[
        "walking", "elliptical", "cycling", "running", "jump_rope"
    ] | None = None
    strength_exercises: list[StrengthExerciseIn] | None = Field(None, max_length=30)
    duration_minutes: Decimal | None = Field(None, ge=0.1, le=1440)


def _number(value):
    return float(value) if value is not None else None


def _exercise_payload(session):
    payload = {
        "id": session.id,
        "date": session.date.isoformat(),
        "kind": session.kind,
        "estimated_kcal": _number(session.estimated_kcal),
        "calorie_mode": "manual" if session.estimated_kcal_is_manual else "automatic",
        "weight_unit": session.weight_unit,
        "intensity": session.intensity,
        "cardio_activity": session.cardio_activity or None,
        "duration_minutes": _number(session.duration_minutes),
        "created_at": session.created_at.isoformat(),
    }
    payload["strength_exercises"] = [
        {
            "id": exercise.id,
            "exercise_name": exercise.exercise_name,
            "sets": [
                {
                    "id": exercise_set.id,
                    "sets": exercise_set.sets,
                    "repetitions": exercise_set.repetitions,
                    "weight_kg": _number(exercise_set.weight_kg),
                    "weight": _number(
                        exercise_set.weight_kg
                        if session.weight_unit == ExerciseSession.WeightUnit.KG
                        else (exercise_set.weight_kg / Decimal("0.453592")).quantize(
                            Decimal("0.01")
                        )
                    ),
                }
                for exercise_set in exercise.sets.all()
            ],
        }
        for exercise in session.strength_exercises.all()
    ]
    return payload


def _validation_response(exc):
    fields = exc.message_dict if hasattr(exc, "message_dict") else {"general": exc.messages}
    return JsonResponse(
        {
            "error": {
                "code": "ejercicio_invalido",
                "message": "Revisa los datos del ejercicio e inténtalo nuevamente.",
                "fields": fields,
            }
        },
        status=400,
    )


def _session_queryset(owner):
    return ExerciseSession.objects.filter(owner=owner).prefetch_related(
        "strength_exercises__sets"
    )


@router.get("/exercises")
def list_exercises(request: HttpRequest, date: Date = None):
    selected_date = date or timezone.localdate()
    sessions = _session_queryset(request.auth).filter(date=selected_date)
    return {
        "date": selected_date.isoformat(),
        "results": [_exercise_payload(session) for session in sessions],
    }


@router.post("/exercises")
def post_exercise(request: HttpRequest, payload: ExerciseCreateIn):
    try:
        session = save_exercise(request.auth, payload.model_dump(exclude_unset=True))
    except ValidationError as exc:
        return _validation_response(exc)
    session = _session_queryset(request.auth).get(pk=session.pk)
    return JsonResponse(_exercise_payload(session), status=201)


@router.patch("/exercises/{exercise_id}")
def patch_exercise(request: HttpRequest, exercise_id: int, payload: ExercisePatchIn):
    session = get_object_or_404(_session_queryset(request.auth), id=exercise_id)
    data = payload.model_dump(exclude_unset=True)
    for field in (
        "date",
        "kind",
        "strength_exercises",
        "duration_minutes",
        "weight_unit",
        "intensity",
        "cardio_activity",
        "calorie_mode",
    ):
        if field in data and data[field] is None:
            data.pop(field)
    try:
        session = save_exercise(request.auth, data, session)
    except ValidationError as exc:
        return _validation_response(exc)
    session = _session_queryset(request.auth).get(pk=session.pk)
    return _exercise_payload(session)


@router.delete("/exercises/{exercise_id}")
def delete_exercise(request: HttpRequest, exercise_id: int):
    session = get_object_or_404(ExerciseSession, id=exercise_id, owner=request.auth)
    session.delete()
    return JsonResponse({"message": "El ejercicio se eliminó."})
