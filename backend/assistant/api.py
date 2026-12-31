from django.db import transaction
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Field, Router, Schema

from assistant.models import ChatMessage, ChatSession
from assistant.services import AssistantUnavailable, generate_answer
from dashboard.services import daily_summary

router = Router()


class ChatSessionCreateIn(Schema):
    title: str | None = Field(None, min_length=1, max_length=120)


class ChatSessionRenameIn(Schema):
    title: str = Field(..., min_length=1, max_length=120)


class ChatMessageCreateIn(Schema):
    message: str = Field(..., min_length=1, max_length=10000)


def _error_response(status, code, message):
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def _session_payload(session):
    return {
        "id": session.id,
        "title": session.title,
        "created_at": session.created_at.isoformat(),
        "updated_at": session.updated_at.isoformat(),
    }


def _message_payload(item):
    return {
        "id": item.id,
        "role": item.role,
        "content": item.content,
        "model_used": item.model_used,
        "created_at": item.created_at.isoformat(),
    }


def _title_from_message(message):
    title = " ".join(message.split())
    return title[:117] + "..." if len(title) > 120 else title


def _owned_sessions(user):
    return ChatSession.objects.filter(user=user)


@router.get("/sessions")
def list_sessions(request: HttpRequest):
    return {
        "results": [
            _session_payload(session)
            for session in _owned_sessions(request.auth)
        ]
    }


@router.post("/sessions")
def create_session(request: HttpRequest, payload: ChatSessionCreateIn):
    title = (payload.title or "Nuevo chat").strip()
    if not title:
        return _error_response(
            400, "titulo_invalido", "El título de la conversación no puede estar vacío."
        )
    session = ChatSession.objects.create(user=request.auth, title=title)
    return JsonResponse(_session_payload(session), status=201)


@router.patch("/sessions/{session_id}")
def rename_session(
    request: HttpRequest, session_id: int, payload: ChatSessionRenameIn
):
    session = get_object_or_404(_owned_sessions(request.auth), id=session_id)
    title = payload.title.strip()
    if not title:
        return _error_response(
            400, "titulo_invalido", "El título de la conversación no puede estar vacío."
        )
    session.title = title
    session.save(update_fields=["title", "updated_at"])
    return _session_payload(session)


@router.delete("/sessions/{session_id}")
def delete_session(request: HttpRequest, session_id: int):
    session = get_object_or_404(_owned_sessions(request.auth), id=session_id)
    session.delete()
    return JsonResponse({"message": "La conversación se eliminó."})


@router.get("/sessions/{session_id}/messages")
def list_messages(request: HttpRequest, session_id: int):
    session = get_object_or_404(_owned_sessions(request.auth), id=session_id)
    return {
        "session": _session_payload(session),
        "results": [
            _message_payload(item) for item in session.messages.all()
        ],
    }


@router.post("/sessions/{session_id}/messages")
def create_message(
    request: HttpRequest, session_id: int, payload: ChatMessageCreateIn
):
    session = get_object_or_404(_owned_sessions(request.auth), id=session_id)
    message = payload.message.strip()
    if not message:
        return _error_response(
            400, "mensaje_invalido", "Escribe una consulta antes de enviarla."
        )

    profile = getattr(request.auth, "profile", None)
    if profile is None or not profile.is_complete:
        return _error_response(
            409,
            "perfil_incompleto",
            "Completa tu perfil antes de consultar al asistente.",
        )

    history = list(
        session.messages.order_by("-created_at", "-id")[:16]
    )
    history.reverse()
    summary = daily_summary(request.auth, timezone.localdate())
    try:
        answer, model_used = generate_answer(profile, summary, message, history)
    except AssistantUnavailable as exc:
        return _error_response(503, "asistente_no_disponible", exc.message)

    with transaction.atomic():
        user_message = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.Role.USER,
            content=message,
        )
        assistant_message = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.Role.ASSISTANT,
            content=answer,
            model_used=model_used,
        )
        if not history:
            session.title = _title_from_message(message)
            session.save(update_fields=["title", "updated_at"])
        else:
            session.save(update_fields=["updated_at"])

    return JsonResponse(
        {
            "session": _session_payload(session),
            "messages": [
                _message_payload(user_message),
                _message_payload(assistant_message),
            ],
        },
        status=201,
    )
