import base64
import ipaddress
import json
import logging
from urllib.parse import urlsplit

from django.conf import settings
from pywebpush import WebPushException, webpush

from arena.models import (
    InAppNotification,
    PushPreference,
    PushSubscription,
)

logger = logging.getLogger(__name__)

PREFERENCE_BY_KIND = {
    InAppNotification.Kind.FRIEND_REQUEST: "friend_requests",
    InAppNotification.Kind.FRIEND_ACCEPTED: "friend_requests",
    InAppNotification.Kind.CHALLENGE_INVITE: "battle_invites",
    InAppNotification.Kind.ARENA_STARTED: "arena_activity",
    InAppNotification.Kind.ARENA_NUDGE: "arena_activity",
    InAppNotification.Kind.ARENA_OVERTAKE: "arena_activity",
    InAppNotification.Kind.ARENA_FINISHED: "arena_activity",
}
PUSH_ENDPOINT_SUFFIXES = (
    "fcm.googleapis.com",
    "updates.push.services.mozilla.com",
    "web.push.apple.com",
)


class PushServiceError(Exception):
    def __init__(self, status, code, message):
        self.status = status
        self.code = code
        self.message = message
        super().__init__(message)


def is_push_configured():
    return bool(
        settings.VAPID_PUBLIC_KEY
        and settings.VAPID_PRIVATE_KEY
        and settings.VAPID_SUBJECT
    )


def _validate_endpoint(endpoint):
    try:
        parsed = urlsplit(endpoint)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except Exception as exc:
        raise PushServiceError(
            400, "push_endpoint_invalid", "El endpoint Push no es válido."
        ) from exc

    try:
        ipaddress.ip_address(host)
        is_ip_address = True
    except ValueError:
        is_ip_address = False

    allowed_host = any(
        host == suffix or host.endswith(f".{suffix}")
        for suffix in PUSH_ENDPOINT_SUFFIXES
    ) or host.endswith(".notify.windows.com")
    if (
        parsed.scheme != "https"
        or not host
        or is_ip_address
        or parsed.username
        or parsed.password
        or (port is not None and port != 443)
        or not allowed_host
    ):
        raise PushServiceError(
            400,
            "push_endpoint_invalid",
            "El endpoint debe pertenecer a un servicio Push compatible.",
        )
    return endpoint


def _decode_key(value, expected_length):
    try:
        decoded = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (ValueError, TypeError) as exc:
        raise PushServiceError(
            400, "push_keys_invalid", "Las claves de la suscripción no son válidas."
        ) from exc
    if len(decoded) != expected_length:
        raise PushServiceError(
            400, "push_keys_invalid", "Las claves de la suscripción no son válidas."
        )


def subscribe_user(user, endpoint, p256dh, auth, user_agent=""):
    endpoint = _validate_endpoint(endpoint)
    _decode_key(p256dh, 65)
    _decode_key(auth, 16)
    if not is_push_configured():
        raise PushServiceError(
            503, "push_not_configured", "Las notificaciones Push aún no están configuradas."
        )

    subscription = PushSubscription.objects.filter(endpoint=endpoint).first()
    if subscription and subscription.user_id != user.id:
        raise PushServiceError(
            409,
            "push_subscription_in_use",
            "Esta suscripción Push ya está asociada a otra cuenta.",
        )
    if subscription is None:
        subscription = PushSubscription(
            user=user,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            user_agent=user_agent[:255],
        )
    else:
        subscription.p256dh = p256dh
        subscription.auth = auth
        subscription.user_agent = user_agent[:255]
    subscription.save()
    return subscription


def unsubscribe_user(user, endpoint):
    endpoint = _validate_endpoint(endpoint)
    return PushSubscription.objects.filter(user=user, endpoint=endpoint).delete()[0]


def get_push_status(user):
    preference, _ = PushPreference.objects.get_or_create(user=user)
    return {
        "configured": is_push_configured(),
        "public_key": settings.VAPID_PUBLIC_KEY if is_push_configured() else None,
        "subscription_count": PushSubscription.objects.filter(user=user).count(),
        "preferences": {
            "enabled": preference.enabled,
            "friend_requests": preference.friend_requests,
            "battle_invites": preference.battle_invites,
            "arena_activity": preference.arena_activity,
        },
    }


def update_push_preferences(user, changes):
    preference, _ = PushPreference.objects.get_or_create(user=user)
    for field, value in changes.items():
        setattr(preference, field, value)
    if changes:
        preference.save(update_fields=[*changes, "updated_at"])
    return get_push_status(user)


def notification_url(notification):
    payload = notification.payload or {}
    arena_id = payload.get("arena_id")
    if arena_id is not None:
        return f"/arena?arenaId={arena_id}"
    if payload.get("friendship_id") is not None:
        return "/arena?tab=friends"
    return "/arena"


def _preference_allows(user, kind):
    preference = PushPreference.objects.filter(user=user).first()
    if preference is None:
        return True
    return preference.enabled and getattr(
        preference, PREFERENCE_BY_KIND.get(kind, "arena_activity")
    )


def _safe_error_message(error, endpoint):
    return str(error).replace(endpoint, "[endpoint redacted]")


def send_push_to_user(user, *, kind, title, body, url, ignore_preferences=False):
    if not is_push_configured():
        return {"sent": 0, "failed": 0}
    if not ignore_preferences and not _preference_allows(user, kind):
        return {"sent": 0, "failed": 0}

    subscriptions = list(PushSubscription.objects.filter(user=user))
    sent = 0
    failed = 0
    data = json.dumps(
        {
            "title": title,
            "body": body,
            "url": url,
            "tag": f"retofit-{kind.lower()}",
        },
        ensure_ascii=False,
    )
    for subscription in subscriptions:
        subscription_info = {
            "endpoint": subscription.endpoint,
            "keys": {"p256dh": subscription.p256dh, "auth": subscription.auth},
        }
        try:
            webpush(
                subscription_info=subscription_info,
                data=data,
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={"sub": settings.VAPID_SUBJECT},
                ttl=60,
                timeout=5,
            )
            sent += 1
        except WebPushException as exc:
            status_code = getattr(exc, "status_code", None)
            logger.warning(
                "Web Push failed: kind=%s error_type=%s http_status=%s message=%s",
                kind,
                type(exc).__name__,
                status_code,
                _safe_error_message(exc, subscription.endpoint),
            )
            failed += 1
            if status_code in {404, 410}:
                subscription.delete()
        except Exception as exc:
            logger.warning(
                "Web Push failed: kind=%s error_type=%s message=%s",
                kind,
                type(exc).__name__,
                _safe_error_message(exc, subscription.endpoint),
            )
            failed += 1
    return {"sent": sent, "failed": failed}


def dispatch_notification_push(notification_id):
    notification = (
        InAppNotification.objects.select_related("recipient")
        .filter(pk=notification_id)
        .first()
    )
    if notification is None:
        return
    try:
        send_push_to_user(
            notification.recipient,
            kind=notification.kind,
            title=notification.title,
            body=notification.body,
            url=notification_url(notification),
        )
    except Exception:
        logger.exception(
            "Unexpected Web Push dispatch error for notification_id=%s",
            notification_id,
        )


def send_test_push(user):
    if not is_push_configured():
        raise PushServiceError(
            503, "push_not_configured", "Las notificaciones Push aún no están configuradas."
        )
    if not PushSubscription.objects.filter(user=user).exists():
        raise PushServiceError(
            409, "push_subscription_missing", "Activa Push en este dispositivo antes de probar."
        )
    result = send_push_to_user(
        user,
        kind=InAppNotification.Kind.ARENA_STARTED,
        title="RetoFit PE",
        body="Las notificaciones Push están listas en este dispositivo.",
        url="/arena",
        ignore_preferences=True,
    )
    return result
