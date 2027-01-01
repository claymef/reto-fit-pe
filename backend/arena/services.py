from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from accounts.models import Profile
from dashboard.services import daily_summary

from arena.models import Friendship, InAppNotification, WarriorProfile, generate_friend_code


class ArenaServiceError(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.code = code
        self.message = message
        super().__init__(message)


def _display_name_for(user):
    profile = Profile.objects.filter(user=user).only("full_name").first()
    display_name = profile.full_name.strip() if profile else ""
    if not display_name:
        display_name = (user.email.partition("@")[0] or "Guerrero").strip()
    return display_name[:80]


def get_warrior_profile(user):
    for _ in range(10):
        try:
            with transaction.atomic():
                warrior, _ = WarriorProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        "friend_code": generate_friend_code(),
                        "display_name": _display_name_for(user),
                    },
                )
            return warrior
        except IntegrityError:
            existing = WarriorProfile.objects.filter(user=user).first()
            if existing is not None:
                return existing
    raise RuntimeError("No se pudo asignar un código de amigo único.")


def _create_notification(recipient, actor, kind, title, body, payload):
    return InAppNotification.objects.create(
        recipient=recipient,
        actor=actor,
        kind=kind,
        title=title,
        body=body[:280],
        payload=payload,
    )


def _notify_friend_accepted(friendship, recipient, actor):
    actor_name = get_warrior_profile(actor).display_name
    return _create_notification(
        recipient=recipient,
        actor=actor,
        kind=InAppNotification.Kind.FRIEND_ACCEPTED,
        title="Solicitud de amistad aceptada",
        body=f"{actor_name} aceptó tu solicitud de amistad.",
        payload={"friendship_id": friendship.id},
    )


def _existing_request_response(friendship, requester, addressee):
    if friendship.status == Friendship.Status.ACCEPTED:
        raise ArenaServiceError(
            409, "amistad_existente", "Ya forman parte del mismo escuadrón."
        )
    if friendship.status == Friendship.Status.PENDING:
        if friendship.requester_id == requester.id:
            raise ArenaServiceError(
                409, "solicitud_pendiente", "Ya enviaste una solicitud a este guerrero."
            )
        friendship.status = Friendship.Status.ACCEPTED
        friendship.save(update_fields=["status", "updated_at"])
        _notify_friend_accepted(friendship, friendship.requester, friendship.addressee)
        _notify_friend_accepted(friendship, friendship.addressee, friendship.requester)
        return friendship, "accepted"

    friendship.requester = requester
    friendship.addressee = addressee
    friendship.status = Friendship.Status.PENDING
    friendship.save(update_fields=["requester", "addressee", "pair_key", "status", "updated_at"])
    _create_friend_request_notification(friendship)
    return friendship, "requested"


def _create_friend_request_notification(friendship):
    requester_name = get_warrior_profile(friendship.requester).display_name
    return _create_notification(
        recipient=friendship.addressee,
        actor=friendship.requester,
        kind=InAppNotification.Kind.FRIEND_REQUEST,
        title="Nueva solicitud de amistad",
        body=f"{requester_name} quiere unirse a tu escuadrón.",
        payload={"friendship_id": friendship.id},
    )


@transaction.atomic
def request_friendship(user, raw_friend_code):
    friend_code = raw_friend_code.strip().upper()
    if not friend_code:
        raise ArenaServiceError(400, "codigo_invalido", "Ingresa un código de amigo.")

    requester_profile = get_warrior_profile(user)
    target_profile = (
        WarriorProfile.objects.select_related("user")
        .filter(friend_code__iexact=friend_code, user__is_active=True)
        .first()
    )
    if target_profile is None:
        raise ArenaServiceError(
            404, "codigo_no_encontrado", "No encontramos ese código de amigo."
        )
    if target_profile.user_id == user.id:
        raise ArenaServiceError(
            400, "codigo_propio", "Ese es tu propio código de amigo."
        )

    pair_key = ":".join(
        str(value) for value in sorted((user.id, target_profile.user_id))
    )
    existing = Friendship.objects.select_for_update().filter(pair_key=pair_key).first()
    if existing is not None:
        return _existing_request_response(
            existing, user, target_profile.user
        )

    try:
        with transaction.atomic():
            friendship = Friendship.objects.create(
                requester=user,
                addressee=target_profile.user,
                status=Friendship.Status.PENDING,
            )
    except IntegrityError:
        existing = Friendship.objects.select_for_update().filter(pair_key=pair_key).first()
        if existing is None:
            raise
        return _existing_request_response(
            existing, user, target_profile.user
        )
    _create_friend_request_notification(friendship)
    return friendship, "requested"


@transaction.atomic
def accept_friendship(user, friendship_id):
    friendship = (
        Friendship.objects.select_for_update()
        .filter(pk=friendship_id, addressee=user)
        .first()
    )
    if friendship is None:
        raise ArenaServiceError(404, "solicitud_no_encontrada", "No encontramos esa solicitud.")
    if friendship.status != Friendship.Status.PENDING:
        raise ArenaServiceError(
            409, "solicitud_no_pendiente", "La solicitud ya no está pendiente."
        )
    friendship.status = Friendship.Status.ACCEPTED
    friendship.save(update_fields=["status", "updated_at"])
    _notify_friend_accepted(friendship, friendship.requester, user)
    return friendship


@transaction.atomic
def decline_friendship(user, friendship_id):
    friendship = (
        Friendship.objects.select_for_update()
        .filter(
            Q(requester=user) | Q(addressee=user),
            pk=friendship_id,
            status=Friendship.Status.PENDING,
        )
        .first()
    )
    if friendship is None:
        raise ArenaServiceError(
            404, "solicitud_no_encontrada", "No encontramos una solicitud pendiente."
        )
    friendship.status = Friendship.Status.DECLINED
    friendship.save(update_fields=["status", "updated_at"])
    return friendship


@transaction.atomic
def remove_friendship(user, friendship_id):
    friendship = (
        Friendship.objects.select_for_update()
        .filter(
            Q(requester=user) | Q(addressee=user),
            pk=friendship_id,
            status=Friendship.Status.ACCEPTED,
        )
        .first()
    )
    if friendship is None:
        raise ArenaServiceError(404, "amistad_no_encontrada", "No encontramos esa amistad.")
    friendship.delete()


def warrior_payload(warrior, *, include_streak=False):
    payload = {
        "id": warrior.id,
        "friend_code": warrior.friend_code,
        "display_name": warrior.display_name,
        "civilization": warrior.civilization,
        "archetype": warrior.archetype,
        "battle_motto": warrior.battle_motto,
        "xp": warrior.xp,
        "level": warrior.level,
        "rank_title": warrior.rank_title,
        "xp_in_level": warrior.xp_in_level,
        "xp_for_next_level": 1000,
        "wins_count": warrior.wins_count,
    }
    if include_streak:
        payload["active_streak_days"] = daily_summary(
            warrior.user, timezone.localdate()
        )["active_streak_days"]
    return payload


def friendship_payload(friendship, user, *, include_streak=False):
    other_user = (
        friendship.addressee
        if friendship.requester_id == user.id
        else friendship.requester
    )
    warrior = get_warrior_profile(other_user)
    return {
        "id": friendship.id,
        "status": friendship.status,
        "created_at": friendship.created_at.isoformat(),
        "updated_at": friendship.updated_at.isoformat(),
        "warrior_profile": warrior_payload(warrior, include_streak=include_streak),
    }


def notification_payload(notification):
    actor_name = None
    if notification.actor_id is not None:
        actor = WarriorProfile.objects.filter(user_id=notification.actor_id).first()
        actor_name = actor.display_name if actor else _display_name_for(notification.actor)
    return {
        "id": notification.id,
        "kind": notification.kind,
        "title": notification.title,
        "body": notification.body,
        "payload": notification.payload,
        "is_read": notification.is_read,
        "created_at": notification.created_at.isoformat(),
        "actor_display_name": actor_name,
    }
