from django.conf import settings
import django.db.models.deletion
from django.db import migrations, models


def migrate_existing_chats(apps, schema_editor):
    ChatSession = apps.get_model("assistant", "ChatSession")
    ChatMessage = apps.get_model("assistant", "ChatMessage")

    for session in ChatSession.objects.all().iterator():
        first_message = (
            ChatMessage.objects.filter(session_id=session.pk, role="usuario")
            .order_by("created_at", "id")
            .first()
        )
        if first_message is not None:
            title = " ".join(first_message.content.split())
            session.title = title[:117] + "..." if len(title) > 120 else title
            session.save(update_fields=["title"])

    ChatMessage.objects.filter(role="usuario").update(role="user")
    ChatMessage.objects.filter(role="asistente").update(role="assistant")


def restore_existing_roles(apps, schema_editor):
    ChatMessage = apps.get_model("assistant", "ChatMessage")
    ChatMessage.objects.filter(role="user").update(role="usuario")
    ChatMessage.objects.filter(role="assistant").update(role="asistente")


class Migration(migrations.Migration):

    dependencies = [
        ("assistant", "0001_initial"),
    ]

    operations = [
        migrations.RenameModel(
            old_name="Conversation",
            new_name="ChatSession",
        ),
        migrations.RenameModel(
            old_name="AssistantMessage",
            new_name="ChatMessage",
        ),
        migrations.RenameField(
            model_name="chatsession",
            old_name="owner",
            new_name="user",
        ),
        migrations.AlterField(
            model_name="chatsession",
            name="user",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="assistant_chat_sessions",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RenameField(
            model_name="chatmessage",
            old_name="conversation",
            new_name="session",
        ),
        migrations.AddField(
            model_name="chatsession",
            name="title",
            field=models.CharField(default="Nuevo chat", max_length=120),
        ),
        migrations.AddField(
            model_name="chatmessage",
            name="model_used",
            field=models.CharField(blank=True, default="", max_length=100),
        ),
        migrations.RunPython(migrate_existing_chats, restore_existing_roles),
        migrations.AlterField(
            model_name="chatmessage",
            name="role",
            field=models.CharField(
                choices=[("user", "Usuario"), ("assistant", "Asistente")],
                max_length=9,
            ),
        ),
        migrations.AddIndex(
            model_name="chatmessage",
            index=models.Index(
                fields=["session", "created_at", "id"],
                name="assistant_c_session_4e59ab_idx",
            ),
        ),
    ]
