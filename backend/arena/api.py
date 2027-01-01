from typing import Literal

from django.db.models import Q
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from ninja import Field, Router, Schema

from arena.models import Friendship, InAppNotification
from arena.services import (
    ArenaServiceError,
    accept_friendship,
    decline_friendship,
    friendship_payload,
    get_warrior_profile,
    notification_payload,
    remove_friendship,
    request_friendship,
    warrior_payload,
)

router = Router()


class WarriorPatchIn(Schema):
    display_name: str | None = Field(None, min_length=1, max_length=80)
    civilization: Literal["ROME", "GREECE", "EGYPT"] | None = None
    archetype: Literal[
        "GLADIATOR", "CENTURION", "SPARTAN", "ATHENA", "PHARAOH", "ANUBIS"
    ] | None = None
    battle_motto: str | None = Field(None, max_length=80)


class FriendRequestIn(Schema):
    friend_code: str = Field(..., min_length=1, max_length=32)


ARCHETYPES_BY_CIVILIZATION = {
    "ROME": {"GLADIATOR", "CENTURION"},
    "GREECE": {"SPARTAN", "ATHENA"},
    "EGYPT": {"PHARAOH", "ANUBIS"},
}
DEFAULT_ARCHETYPE_BY_CIVILIZATION = {
    "ROME": "GLADIATOR",
    "GREECE": "SPARTAN",
    "EGYPT": "PHARAOH",
}


def _error_response(status, code, message):
    return JsonResponse(
        {"error": {"code": code, "message": message}},
        status=status,
    )


def _service_error_response(exc):
    return _error_response(exc.status, exc.code, exc.message)


@router.get("/warrior/me")
def get_my_warrior(request: HttpRequest):
    warrior = get_warrior_profile(request.auth)
    return warrior_payload(warrior)


@router.patch("/warrior/me")
def patch_my_warrior(request: HttpRequest, payload: WarriorPatchIn):
    warrior = get_warrior_profile(request.auth)
    changes = payload.model_dump(exclude_unset=True)
    civilization = changes.get("civilization") or warrior.civilization
    archetype = changes.get("archetype")
    if archetype is None:
        archetype = (
            DEFAULT_ARCHETYPE_BY_CIVILIZATION[civilization]
            if civilization != warrior.civilization
            else warrior.archetype
        )
    if archetype not in ARCHETYPES_BY_CIVILIZATION[civilization]:
        return _error_response(
            400,
            "arquetipo_invalido",
            "El arquetipo elegido no pertenece a esa civilización.",
        )

    if "display_name" in changes and changes["display_name"] is not None:
        warrior.display_name = changes["display_name"].strip()
        if not warrior.display_name:
            return _error_response(
                400, "nombre_invalido", "El nombre de guerrero no puede estar vacío."
            )
    if "battle_motto" in changes:
        warrior.battle_motto = (changes["battle_motto"] or "").strip()
    warrior.civilization = civilization
    warrior.archetype = archetype
    warrior.save()
    return warrior_payload(warrior)


@router.get("/friends")
def list_friends(request: HttpRequest):
    user = request.auth
    accepted = (
        Friendship.objects.filter(status=Friendship.Status.ACCEPTED)
        .filter(Q(requester=user) | Q(addressee=user))
        .select_related("requester", "addressee")
    )
    incoming = (
        Friendship.objects.filter(addressee=user, status=Friendship.Status.PENDING)
        .select_related("requester", "addressee")
    )
    outgoing = (
        Friendship.objects.filter(requester=user, status=Friendship.Status.PENDING)
        .select_related("requester", "addressee")
    )
    return {
        "friends": [
            friendship_payload(item, user, include_streak=True)
            for item in accepted
        ],
        "incoming_requests": [
            friendship_payload(item, user) for item in incoming
        ],
        "outgoing_requests": [
            friendship_payload(item, user) for item in outgoing
        ],
    }


@router.post("/friends/request")
def post_friend_request(request: HttpRequest, payload: FriendRequestIn):
    try:
        friendship, result = request_friendship(
            request.auth, payload.friend_code
        )
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return JsonResponse(
        {
            "message": (
                "La solicitud cruzada se aceptó automáticamente."
                if result == "accepted"
                else "La solicitud de amistad se envió."
            ),
            "result": result,
            "friendship": friendship_payload(friendship, request.auth),
        },
        status=200 if result == "accepted" else 201,
    )


@router.post("/friends/{friendship_id}/accept")
def post_accept_friend(request: HttpRequest, friendship_id: int):
    try:
        friendship = accept_friendship(request.auth, friendship_id)
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return {
        "message": "La solicitud de amistad fue aceptada.",
        "friendship": friendship_payload(friendship, request.auth, include_streak=True),
    }


@router.post("/friends/{friendship_id}/decline")
def post_decline_friend(request: HttpRequest, friendship_id: int):
    try:
        decline_friendship(request.auth, friendship_id)
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return {"message": "La solicitud de amistad fue rechazada."}


@router.delete("/friends/{friendship_id}")
def delete_friend(request: HttpRequest, friendship_id: int):
    try:
        remove_friendship(request.auth, friendship_id)
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return {"message": "La amistad se eliminó."}


@router.get("/notifications")
def list_notifications(request: HttpRequest):
    notifications = InAppNotification.objects.filter(recipient=request.auth)
    return {
        "unread_count": notifications.filter(is_read=False).count(),
        "items": [
            notification_payload(item)
            for item in notifications.select_related("actor")[:30]
        ],
    }


@router.post("/notifications/{notification_id}/read")
def post_mark_notification_read(request: HttpRequest, notification_id: int):
    notification = get_object_or_404(
        InAppNotification,
        id=notification_id,
        recipient=request.auth,
    )
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    return {"message": "La notificación se marcó como leída."}


@router.post("/notifications/read-all")
def post_mark_all_notifications_read(request: HttpRequest):
    InAppNotification.objects.filter(
        recipient=request.auth,
        is_read=False,
    ).update(is_read=True)
    return {"message": "Todas las notificaciones se marcaron como leídas."}
