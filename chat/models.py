"""Saved chats for اشرحلي: one row per conversation, one row per message.

Everything here belongs to one account. The list and every read are filtered by the
signed-in owner, exactly like لخصلي and عمل امتحان.
"""
from django.conf import settings
from django.db import models


class ChatThread(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_threads"
    )
    title = models.CharField("العنوان", max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class ChatMessage(models.Model):
    class Role(models.TextChoices):
        USER = "user", "السؤال"
        ASSISTANT = "assistant", "الإجابة"

    thread = models.ForeignKey(ChatThread, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=12, choices=Role.choices)
    text = models.TextField()
    source = models.CharField(max_length=12, blank=True, default="")  # general | lesson | file
    engine = models.CharField(max_length=40, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.role}: {self.text[:40]}"
