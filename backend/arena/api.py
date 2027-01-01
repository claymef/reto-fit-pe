from typing import Literal

from django.db.models import Q
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from ninja import Field, Router, Schema

from arena.models import (
    ArenaParticipant,
    BattleArena,
    Friendship,
    InAppNotification,
)
from arena.services import (
    ARCHETYPES_BY_CIVILIZATION,
    CIVILIZATION_VALUES,
    DEFAULT_ARCHETYPE_BY_CIVILIZATION,
    ArenaServiceError,
    accept_friendship,
    accept_battle_invitation,
    battle_arena_payload,
    cancel_battle_arena,
    create_battle_arena,
    decline_battle_invitation,
    decline_friendship,
    evaluate_and_grant_medals,
    friendship_payload,
    get_warrior_profile,
    notification_payload,
    remove_friendship,
    request_friendship,
    send_arena_nudge,
    sync_arena_scores,
    warrior_payload,
)
from arena.push import (
    PushServiceError,
    get_push_status,
    send_test_push,
    subscribe_user,
    unsubscribe_user,
    update_push_preferences,
)

router = Router()


class WarriorPatchIn(Schema):
    display_name: str | None = Field(None, min_length=1, max_length=80)
    civilization: Literal["ROME", "GREECE", "EGYPT", "INCA", "AZTEC", "NORSE"] | None = None
    archetype: Literal[
        "GLADIATOR",
        "CENTURION",
        "SPARTAN",
        "ATHENA",
        "PHARAOH",
        "ANUBIS",
        "AUCA_RUNA",
        "CHASQUI",
        "EAGLE_WARRIOR",
        "JAGUAR_WARRIOR",
        "BERSERKER",
        "VALKYRIE",
    ] | None = None
    battle_motto: str | None = Field(None, max_length=80)


class FriendRequestIn(Schema):
    friend_code: str = Field(..., min_length=1, max_length=32)


class BattleCreateIn(Schema):
    title: str = Field(..., min_length=1, max_length=100)
    mode: Literal["DUEL_1V1", "COLISEUM_GROUP", "COOP_BOSS", "SQUAD_WAR"]
    metric: Literal[
        "ACTIVE_KCAL",
        "CALORIE_PRECISION",
        "WORKOUT_MINUTES",
        "CONSISTENCY_DAYS",
    ]
    duration_days: Literal[3, 7, 14, 30]
    friendship_ids: list[int] = Field(default_factory=list, max_length=9)
    team_a_friend_ids: list[int] = Field(default_factory=list, max_length=11)
    team_b_friend_ids: list[int] = Field(default_factory=list, max_length=11)
    team_a_name: str | None = Field(None, max_length=50)
    team_b_name: str | None = Field(None, max_length=50)
    boss_archetype: Literal[
        "COLOSSUS",
        "MINOTAUR",
        "SPHINX",
        "AMARU",
        "CIPACTLI",
        "FENRIR",
        "SUPAY",
        "HUITZILOPOCHTLI",
        "ARES",
        "RA_SUPREME",
    ] | None = None
    difficulty: Literal["WARRIOR", "ELITE", "TITAN"] = "WARRIOR"
    boss_target_points: int | None = Field(None, ge=0, le=10_000_000)


class ArenaNudgeIn(Schema):
    message: str = Field(..., min_length=1, max_length=120)
    target_participant_id: int | None = None
    target_user_id: int | None = None
    target_scope: Literal["ALL", "ALLY_TEAM", "ENEMY_TEAM"] = "ALL"


class PushSubscriptionKeysIn(Schema):
    p256dh: str = Field(..., min_length=1, max_length=128)
    auth: str = Field(..., min_length=1, max_length=64)


class PushSubscriptionIn(Schema):
    endpoint: str = Field(..., min_length=16, max_length=2048)
    keys: PushSubscriptionKeysIn
    user_agent: str | None = Field(None, max_length=255)


class PushUnsubscribeIn(Schema):
    endpoint: str = Field(..., min_length=16, max_length=2048)


class PushPreferencesIn(Schema):
    enabled: bool | None = None
    friend_requests: bool | None = None
    battle_invites: bool | None = None
    arena_activity: bool | None = None


def _error_response(status, code, message):
    return JsonResponse(
        {"error": {"code": code, "message": message}},
        status=status,
    )


def _service_error_response(exc):
    return _error_response(exc.status, exc.code, exc.message)


def _push_error_response(exc):
    return _error_response(exc.status, exc.code, exc.message)


@router.get("/warrior/me")
def get_my_warrior(request: HttpRequest):
    warrior = get_warrior_profile(request.auth)
    evaluate_and_grant_medals(request.auth)
    return warrior_payload(warrior, include_medals=True)


@router.patch("/warrior/me")
def patch_my_warrior(request: HttpRequest, payload: WarriorPatchIn):
    warrior = get_warrior_profile(request.auth)
    changes = payload.model_dump(exclude_unset=True)
    civilization = changes.get("civilization") or warrior.civilization
    if civilization not in CIVILIZATION_VALUES:
        return _error_response(
            400,
            "civilizacion_invalida",
            "La civilización elegida no está disponible.",
        )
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
    return warrior_payload(warrior, include_medals=True)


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


@router.get("/push/status")
def get_push_settings(request: HttpRequest):
    return get_push_status(request.auth)


@router.post("/push/subscribe")
def post_push_subscription(request: HttpRequest, payload: PushSubscriptionIn):
    try:
        subscription = subscribe_user(
            request.auth,
            endpoint=payload.endpoint,
            p256dh=payload.keys.p256dh,
            auth=payload.keys.auth,
            user_agent=payload.user_agent or "",
        )
    except PushServiceError as exc:
        return _push_error_response(exc)
    return {
        "message": "Este dispositivo quedó suscrito a las notificaciones Push.",
        "id": subscription.id,
    }


@router.post("/push/unsubscribe")
def post_push_unsubscription(request: HttpRequest, payload: PushUnsubscribeIn):
    try:
        removed = unsubscribe_user(request.auth, payload.endpoint)
    except PushServiceError as exc:
        return _push_error_response(exc)
    return {
        "message": "Se revocó la suscripción Push de este dispositivo.",
        "removed": removed,
    }


@router.patch("/push/preferences")
def patch_push_preferences(request: HttpRequest, payload: PushPreferencesIn):
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    return update_push_preferences(request.auth, changes)


@router.post("/push/test")
def post_test_push(request: HttpRequest):
    try:
        result = send_test_push(request.auth)
    except PushServiceError as exc:
        return _push_error_response(exc)
    return {
        "message": (
            "La notificación de prueba se envió."
            if result["sent"]
            else "No se pudo entregar la notificación de prueba."
        ),
        **result,
    }


@router.get("/battles")
def list_battles(request: HttpRequest):
    user = request.auth
    active_ids = list(
        ArenaParticipant.objects.filter(
            user=user,
            status=ArenaParticipant.Status.JOINED,
            arena__status=BattleArena.Status.ACTIVE,
        )
        .values_list("arena_id", flat=True)
        .distinct()
    )
    for arena_id in active_ids:
        sync_arena_scores(BattleArena(id=arena_id))

    invitations = (
        ArenaParticipant.objects.filter(
            user=user,
            status=ArenaParticipant.Status.INVITED,
            arena__status__in=[
                BattleArena.Status.PENDING,
                BattleArena.Status.ACTIVE,
            ],
        )
        .select_related("arena")
        .order_by("-arena__created_at")
    )
    current = (
        ArenaParticipant.objects.filter(
            user=user,
            status=ArenaParticipant.Status.JOINED,
            arena__status__in=[
                BattleArena.Status.PENDING,
                BattleArena.Status.ACTIVE,
            ],
        )
        .select_related("arena")
        .order_by("-arena__created_at")
    )
    completed = (
        ArenaParticipant.objects.filter(
            user=user,
            status=ArenaParticipant.Status.JOINED,
            arena__status=BattleArena.Status.COMPLETED,
        )
        .select_related("arena")
        .order_by("-arena__created_at")
    )
    return {
        "invitations": [
            battle_arena_payload(item.arena, user) for item in invitations
        ],
        "active": [
            battle_arena_payload(item.arena, user) for item in current
        ],
        "completed": [
            battle_arena_payload(item.arena, user) for item in completed
        ],
    }


@router.post("/battles")
def post_create_battle(request: HttpRequest, payload: BattleCreateIn):
    try:
        arena = create_battle_arena(
            request.auth,
            payload.model_dump(exclude_unset=True),
        )
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return JsonResponse(
        battle_arena_payload(arena, request.auth, include_feed=True),
        status=201,
    )


@router.get("/battles/{arena_id}")
def get_battle(request: HttpRequest, arena_id: int):
    arena = (
        BattleArena.objects.filter(
            pk=arena_id,
            participants__user=request.auth,
        )
        .distinct()
        .first()
    )
    if arena is None:
        return _error_response(
            404, "arena_no_encontrada", "No encontramos esa Arena."
        )
    if arena.status == BattleArena.Status.ACTIVE:
        sync_arena_scores(arena)
        arena.refresh_from_db()
    return battle_arena_payload(arena, request.auth, include_feed=True)


@router.post("/battles/{arena_id}/accept")
def post_accept_battle(request: HttpRequest, arena_id: int):
    try:
        arena = accept_battle_invitation(request.auth, arena_id)
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return {
        "message": "Te uniste a la Arena.",
        "battle": battle_arena_payload(arena, request.auth, include_feed=True),
    }


@router.post("/battles/{arena_id}/decline")
def post_decline_battle(request: HttpRequest, arena_id: int):
    try:
        decline_battle_invitation(request.auth, arena_id)
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return {"message": "La invitación fue rechazada."}


@router.post("/battles/{arena_id}/cancel")
def post_cancel_battle(request: HttpRequest, arena_id: int):
    try:
        cancel_battle_arena(request.auth, arena_id)
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return {"message": "La Arena se canceló."}


@router.post("/battles/{arena_id}/nudge")
def post_arena_nudge(request: HttpRequest, arena_id: int, payload: ArenaNudgeIn):
    try:
        event = send_arena_nudge(
            request.auth,
            arena_id,
            payload.message,
            target_participant_id=payload.target_participant_id,
            target_scope=payload.target_scope,
            target_user_id=payload.target_user_id,
        )
    except ArenaServiceError as exc:
        return _service_error_response(exc)
    return JsonResponse(
        {
            "message": "El ánimo se envió.",
            "event": {
                "id": event.id,
                "kind": event.kind,
                "message": event.message,
                "created_at": event.created_at.isoformat(),
            },
        },
        status=201,
    )
