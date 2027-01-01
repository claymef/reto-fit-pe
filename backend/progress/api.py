from datetime import date as Date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from ninja import Field, Router, Schema

from accounts.models import Profile
from progress.models import WeighIn
from progress.services import (
    create_weigh_in,
    delete_weigh_in,
    update_weigh_in,
    validate_date_range,
)
from progress.weight_projection import build_weight_projection

router = Router()


class WeighInCreateIn(Schema):
    date: Date
    weight_kg: Decimal = Field(..., ge=25, le=500)


class WeighInPatchIn(Schema):
    date: Date | None = None
    weight_kg: Decimal | None = Field(None, ge=25, le=500)


def _weigh_in_payload(weigh_in):
    return {
        "id": weigh_in.id,
        "date": weigh_in.measurement_date.isoformat(),
        "weight_kg": float(weigh_in.weight_kg),
        "created_at": weigh_in.created_at.isoformat(),
    }


def _validation_response(exc):
    fields = exc.message_dict if hasattr(exc, "message_dict") else {"general": exc.messages}
    return JsonResponse(
        {
            "error": {
                "code": "pesaje_invalido",
                "message": "Revisa la fecha y el peso registrados e inténtalo nuevamente.",
                "fields": fields,
            }
        },
        status=400,
    )


@router.get("/weigh-ins")
def list_weigh_ins(
    request: HttpRequest,
    start_date: Date = None,
    end_date: Date = None,
):
    try:
        validate_date_range(start_date, end_date)
    except ValidationError as exc:
        return _validation_response(exc)
    weigh_ins = WeighIn.objects.filter(owner=request.auth)
    if start_date is not None:
        weigh_ins = weigh_ins.filter(measurement_date__gte=start_date)
    if end_date is not None:
        weigh_ins = weigh_ins.filter(measurement_date__lte=end_date)
    return {"results": [_weigh_in_payload(item) for item in weigh_ins]}


@router.post("/weigh-ins")
def post_weigh_in(request: HttpRequest, payload: WeighInCreateIn):
    try:
        weigh_in = create_weigh_in(
            request.auth,
            {
                "measurement_date": payload.date,
                "weight_kg": payload.weight_kg,
            },
        )
    except ValidationError as exc:
        return _validation_response(exc)
    return JsonResponse(_weigh_in_payload(weigh_in), status=201)


@router.patch("/weigh-ins/{weigh_in_id}")
def patch_weigh_in(
    request: HttpRequest,
    weigh_in_id: int,
    payload: WeighInPatchIn,
):
    weigh_in = get_object_or_404(WeighIn, id=weigh_in_id, owner=request.auth)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return _validation_response(
            ValidationError({"general": "Indica qué dato del pesaje deseas corregir."})
        )
    if changes.get("date") is None:
        changes.pop("date")
    if changes.get("weight_kg") is None:
        changes.pop("weight_kg")
    if not changes:
        return _validation_response(
            ValidationError({"general": "Indica qué dato del pesaje deseas corregir."})
        )
    if "date" in changes:
        changes["measurement_date"] = changes.pop("date")
    try:
        weigh_in = update_weigh_in(weigh_in, changes)
    except ValidationError as exc:
        return _validation_response(exc)
    return _weigh_in_payload(weigh_in)


@router.delete("/weigh-ins/{weigh_in_id}")
def remove_weigh_in(request: HttpRequest, weigh_in_id: int):
    weigh_in = get_object_or_404(WeighIn, id=weigh_in_id, owner=request.auth)
    delete_weigh_in(weigh_in)
    return JsonResponse({"message": "El pesaje se eliminó."})


@router.get("/progress/weight-projection")
def get_weight_projection(request: HttpRequest):
    profile = get_object_or_404(Profile, user=request.auth)
    weigh_ins = WeighIn.objects.filter(owner=request.auth)
    return build_weight_projection(request.auth, profile, weigh_ins)
