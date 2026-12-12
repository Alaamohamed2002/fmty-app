"""Account-owned records for لخصلي.

Everything here belongs to one user. There is no shared or public record, and the
query helpers in ``selectors`` are the only way views reach them, always filtered by
the signed-in user.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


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
