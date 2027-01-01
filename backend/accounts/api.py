from decimal import Decimal
from typing import Literal

from django.conf import settings
from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpRequest, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from ninja import Field, Router, Schema
from ninja_jwt.tokens import RefreshToken
from accounts.models import Account, Profile
from accounts.services import update_profile
from core.auth import csrf_protected_cookie
from ninja_jwt.exceptions import TokenError

auth_router = Router()
profile_router = Router()


def _error_response(status, code, message, fields=None):
    error = {"code": code, "message": message}
    if fields is not None:
        error["fields"] = fields
    return JsonResponse({"error": error}, status=status)


class RegisterIn(Schema):
    email: str = Field(..., max_length=254)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=200)


class LoginIn(Schema):
    email: str = Field(..., max_length=254)
    password: str = Field(..., max_length=128)


class ProfileUpdateIn(Schema):
    full_name: str = Field(..., min_length=1, max_length=200)
    sex: Literal["hombre", "mujer"]
    age: int = Field(..., ge=18, le=120)
    height_cm: Decimal = Field(..., ge=100, le=250)
    current_weight_kg: Decimal = Field(..., ge=25, le=500)
    goal_weight_kg: Decimal = Field(..., ge=25, le=500)
    profession: str = Field(..., min_length=1, max_length=120)
    work_activity_level: Literal["sedentario", "ligero", "moderado", "intenso"]
    gym_days_per_week: int = Field(..., ge=0, le=7)
    allergies_restrictions: str = Field("", max_length=2000)
    routine_notes: str = Field("", max_length=4000)
    exercise_calorie_mode: Literal["FIXED", "HALF", "FULL"] = "FIXED"


def _auth_cookies(response, refresh_token):
    response.set_cookie(
        "refresh_token",
        str(refresh_token),
        max_age=int(settings.NINJA_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=not settings.DEBUG,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        path="/api/v1/auth/",
    )
    return response


def _profile_payload(profile):
    def number(value):
        return float(value) if value is not None else None

    return {
        "full_name": profile.full_name,
        "sex": profile.sex or None,
        "age": profile.age,
        "height_cm": number(profile.height_cm),
        "current_weight_kg": number(profile.current_weight_kg),
        "goal_weight_kg": number(profile.goal_weight_kg),
        "profession": profile.profession or None,
        "work_activity_level": profile.work_activity_level or None,
        "gym_days_per_week": profile.gym_days_per_week,
        "allergies_restrictions": profile.allergies_restrictions,
        "routine_notes": profile.routine_notes,
        "bmr_kcal": number(profile.bmr_kcal),
        "base_tdee_kcal": number(profile.base_tdee_kcal),
        "daily_calorie_goal_kcal": number(profile.daily_calorie_goal_kcal),
        "exercise_calorie_mode": profile.exercise_calorie_mode,
        "protein_goal_g": number(profile.protein_goal_g),
        "carbohydrate_goal_g": number(profile.carbohydrate_goal_g),
        "fat_goal_g": number(profile.fat_goal_g),
        "is_complete": profile.is_complete,
    }


@auth_router.get("/csrf", auth=None)
def csrf_token(request: HttpRequest):
    token = get_token(request)
    response = JsonResponse({"csrf_token": token})
    response.set_cookie(
        "csrftoken",
        token,
        httponly=False,
        secure=not settings.DEBUG,
        samesite=settings.CSRF_COOKIE_SAMESITE,
        path="/",
    )
    return response


@auth_router.post("/register", auth=None)
def register(request: HttpRequest, payload: RegisterIn):
    email = payload.email.strip().lower()
    full_name = payload.full_name.strip()
    try:
        validate_email(email)
    except DjangoValidationError:
        return _error_response(
            400, "correo_invalido", "Ingresa un correo electrónico válido."
        )
    if not full_name or len(full_name) > 200:
        return _error_response(
            400,
            "nombre_invalido",
            "El nombre completo es obligatorio y no debe exceder 200 caracteres.",
        )
    if Account.objects.filter(email__iexact=email).exists():
        return _error_response(
            409,
            "cuenta_existente",
            "Ya existe una cuenta con ese correo electrónico.",
        )
    try:
        password_validation.validate_password(payload.password)
    except DjangoValidationError:
        return _error_response(
            400,
            "contrasena_invalida",
            "La contraseña no cumple los requisitos de seguridad.",
        )

    with transaction.atomic():
        user = Account.objects.create_user(email=email, password=payload.password)
        Profile.objects.create(user=user, full_name=full_name)
    return JsonResponse(
        {"message": "La cuenta se creó. Inicia sesión para continuar."}, status=201
    )


@auth_router.post("/login", auth=None)
def login(request: HttpRequest, payload: LoginIn):
    user = authenticate(
        request,
        username=payload.email.strip().lower(),
        password=payload.password,
    )
    if user is None or not user.is_active:
        return _error_response(
            401,
            "credenciales_invalidas",
            "El correo o la contraseña no son correctos.",
        )

    refresh = RefreshToken.for_user(user)
    response = JsonResponse(
        {
            "access_token": str(refresh.access_token),
            "expires_in": int(settings.NINJA_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
            "profile": _profile_payload(user.profile),
        }
    )
    return _auth_cookies(response, refresh)


@auth_router.post("/refresh", auth=csrf_protected_cookie)
def refresh_access_token(request: HttpRequest):
    raw_refresh = request.COOKIES.get("refresh_token")
    if not raw_refresh:
        return _error_response(
            401,
            "sesion_expirada",
            "La sesión expiró. Inicia sesión nuevamente.",
        )
    try:
        old_refresh = RefreshToken(raw_refresh)
        user = Account.objects.get(pk=old_refresh["user_id"], is_active=True)
        new_refresh = RefreshToken.for_user(user)
        old_refresh.blacklist()
    except (TokenError, Account.DoesNotExist, KeyError):
        response = JsonResponse(
            {
                "error": {
                    "code": "sesion_expirada",
                    "message": "La sesión expiró. Inicia sesión nuevamente.",
                }
            },
            status=401,
        )
        response.delete_cookie("refresh_token", path="/api/v1/auth/")
        return response

    response = JsonResponse({"access_token": str(new_refresh.access_token)})
    return _auth_cookies(response, new_refresh)


@auth_router.post("/logout", auth=csrf_protected_cookie)
def logout(request: HttpRequest):
    raw_refresh = request.COOKIES.get("refresh_token")
    if raw_refresh:
        try:
            RefreshToken(raw_refresh).blacklist()
        except TokenError:
            pass
    response = JsonResponse({"message": "Se cerró la sesión."})
    response.delete_cookie("refresh_token", path="/api/v1/auth/")
    return response


@profile_router.get("/me")
def get_my_profile(request: HttpRequest):
    profile = get_object_or_404(Profile, user=request.auth)
    return _profile_payload(profile)


@profile_router.put("/me")
def put_my_profile(request: HttpRequest, payload: ProfileUpdateIn):
    profile = get_object_or_404(Profile, user=request.auth)
    data = payload.model_dump()
    for field in ("full_name", "profession"):
        data[field] = data[field].strip()
    if not data["full_name"] or not data["profession"]:
        return _error_response(
            400,
            "perfil_invalido",
            "El nombre completo y la profesión son obligatorios.",
        )
    try:
        update_profile(profile, data)
    except DjangoValidationError as exc:
        return _error_response(
            400,
            "perfil_invalido",
            "Revisa los datos del perfil e inténtalo nuevamente.",
            exc.message_dict if hasattr(exc, "message_dict") else {},
        )
    return _profile_payload(profile)
