"""Account-owned records for لخصلي.

Everything here belongs to one user. There is no shared or public record, and the
query helpers in ``selectors`` are the only way views reach them, always filtered by
the signed-in user.
"""
import os
import uuid
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Length(models.TextChoices):
    SHORT = "short", "قصير"
    MEDIUM = "medium", "متوسط"
    DETAILED = "detailed", "مفصّل"


class Conversation(models.Model):
    """One chat with لخصلي. Private to its owner."""

    class SourceKind(models.TextChoices):
        TEXT = "text", "نص ملصوق"
        PDF = "pdf", "ملف PDF"
        IMAGES = "images", "صور"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lakhli_conversations",
        verbose_name="صاحب المحادثة",
    )
    title = models.CharField("العنوان", max_length=120)
    source_kind = models.CharField(
        "نوع المصدر", max_length=10, choices=SourceKind.choices, default=SourceKind.TEXT
    )
    created_at = models.DateTimeField("اتعملت", auto_now_add=True)
    updated_at = models.DateTimeField("آخر رسالة", auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["owner", "-updated_at"], name="lakhli_conv_owner_idx")]

    def __str__(self):
        return f"{self.title} (#{self.pk})"


class Message(models.Model):
    """A line in a conversation: what the person sent, or what لخصلي answered."""

    class Role(models.TextChoices):
        USER = "user", "المستخدم"
        ASSISTANT = "assistant", "لخصلي"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages", verbose_name="المحادثة"
    )
    role = models.CharField("مين كتبها", max_length=10, choices=Role.choices)
    text = models.TextField("النص")
    length = models.CharField("طول الملخص", max_length=10, choices=Length.choices, blank=True)
    engine = models.CharField("المحرك", max_length=40, blank=True)
    is_placeholder = models.BooleanField(
        "رد مؤقت", default=False, help_text="رد مش حقيقي، بيتقال فيه إن الحاجة لسه مش متوصلة."
    )
    created_at = models.DateTimeField("اتكتبت", auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["conversation", "created_at"], name="lakhli_msg_conv_idx")]

    def __str__(self):
        return f"{self.role}: {self.text[:40]}"


class SavedSummary(models.Model):
    """A summary the person chose to keep. It holds the summary text only.

    The source text, images and PDFs are not stored anywhere, so a saved summary can
    never be used to rebuild the original document.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lakhli_summaries",
        verbose_name="صاحب الملخص",
    )
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="saved_summaries",
        verbose_name="المحادثة",
    )
    source_message = models.ForeignKey(
        Message,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="saved_copies",
        verbose_name="الرسالة الأصلية",
    )
    title = models.CharField("العنوان", max_length=120)
    text = models.TextField("نص الملخص")
    length = models.CharField("طول الملخص", max_length=10, choices=Length.choices, blank=True)
    engine = models.CharField("المحرك", max_length=40, blank=True)
    created_at = models.DateTimeField("اتحفظ", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["owner", "-created_at"], name="lakhli_summary_owner_idx")]

    def clean(self):
        super().clean()
        if self.conversation_id and self.owner_id and self.conversation.owner_id != self.owner_id:
            raise ValidationError("الملخص والمحادثة لازم يكونوا لنفس الحساب.")

    def __str__(self):
        return f"{self.title} (#{self.pk})"


def new_upload_token():
    """A fresh token per upload.

    The default has to be a callable: ``uuid.uuid4().hex`` written inline is evaluated
    once when the module loads, so every row got the same token and the second upload
    of the day died on the unique constraint.
    """
    return uuid.uuid4().hex


class PendingUpload(models.Model):
    """A file arriving in pieces, owned by one account.

    A whole PDF can be far larger than one request may carry, so the browser sends it
    in slices and this row tracks where it got to. The bytes sit in a private temporary
    file that is deleted the moment the file has been read, or after a few hours if it
    never finishes.
    """

    TTL_HOURS = 6

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token = models.CharField(max_length=32, unique=True, default=new_upload_token)
    filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=120, blank=True, default="")
    total_bytes = models.BigIntegerField(default=0)
    received_bytes = models.BigIntegerField(default=0)
    path = models.CharField(max_length=255)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    @staticmethod
    def directory():
        base = Path(settings.MEDIA_ROOT).parent / "pending-uploads"
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        return base

    def open_for_write(self, mode="ab"):
        return open(self.path, mode)

    def discard(self):
        """Remove the bytes and the row. Safe to call twice."""
        try:
            os.unlink(self.path)
        except OSError:
            pass
        self.delete()

    @classmethod
    def prune(cls):
        cutoff = timezone.now() - timezone.timedelta(hours=cls.TTL_HOURS)
        for row in cls.objects.filter(created_at__lt=cutoff):
            row.discard()

    def __str__(self):
        return f"{self.filename} ({self.received_bytes}/{self.total_bytes})"
