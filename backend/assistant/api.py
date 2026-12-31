from django.db import transaction
from django.http import HttpRequest, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Field, Router, Schema

from assistant.models import AssistantMessage, Conversation
from assistant.services import AssistantUnavailable, generate_answer
from dashboard.services import daily_summary

router = Router()


class AssistantChatIn(Schema):
    message: str = Field(..., min_length=1, max_length=10000)
    conversation_id: int | None = None


def _error_response(status, code, message):
    return JsonResponse({"error": {"code": code, "message": message}}, status=status)


def _message_payload(item):
    return {
        "id": item.id,
        "role": item.role,
        "content": item.content,
        "created_at": item.created_at.isoformat(),
    }


@router.post("/chat")
def post_chat(request: HttpRequest, payload: AssistantChatIn):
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

    conversation = None
    history = ()
    if payload.conversation_id is not None:
        conversation = get_object_or_404(
            Conversation, id=payload.conversation_id, owner=request.auth
        )
        history = list(conversation.messages.all())

    summary = daily_summary(request.auth, timezone.localdate())
    try:
        answer = generate_answer(profile, summary, message, history)
    except AssistantUnavailable as exc:
        return _error_response(503, "asistente_no_disponible", exc.message)

    with transaction.atomic():
        if conversation is None:
            conversation = Conversation.objects.create(owner=request.auth)
        AssistantMessage.objects.create(
            conversation=conversation,
            role=AssistantMessage.Role.USER,
            content=message,
        )
        assistant_message = AssistantMessage.objects.create(
            conversation=conversation,
            role=AssistantMessage.Role.ASSISTANT,
            content=answer,
        )
        conversation.save(update_fields=["updated_at"])

    return JsonResponse(
        {
            "conversation_id": conversation.id,
            "answer": assistant_message.content,
            "created_at": assistant_message.created_at.isoformat(),
        },
        status=201,
    )


@router.get("/conversations/{conversation_id}")
def get_conversation(request: HttpRequest, conversation_id: int):
    conversation = get_object_or_404(
        Conversation, id=conversation_id, owner=request.auth
    )
    return {
        "id": conversation.id,
        "created_at": conversation.created_at.isoformat(),
        "updated_at": conversation.updated_at.isoformat(),
        "messages": [
            _message_payload(item) for item in conversation.messages.all()
        ],
    }


@router.delete("/conversations/{conversation_id}")
def delete_conversation(request: HttpRequest, conversation_id: int):
    conversation = get_object_or_404(
        Conversation, id=conversation_id, owner=request.auth
    )
    conversation.delete()
    return JsonResponse({"message": "La conversación se eliminó."})
