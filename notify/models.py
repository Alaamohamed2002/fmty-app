"""The bell: one row per thing worth telling her about her own tasks.

A notification is made once and never remade: the key says what it is about, so opening a
page ten times does not leave ten copies of the same reminder.
"""
from django.conf import settings
from django.db import models


class Notification(models.Model):
    OVERDUE = "task_overdue"
    SOON = "task_soon"
    KINDS = ((OVERDUE, "فات معادها"), (SOON, "معادها قرّب"))

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=20, choices=KINDS)
    key = models.CharField(max_length=120)
    title_ar = models.CharField(max_length=160)
    title_en = models.CharField(max_length=160)
    body_ar = models.CharField(max_length=300, blank=True, default="")
    body_en = models.CharField(max_length=300, blank=True, default="")
    task = models.ForeignKey(
        "board.BoardTask", on_delete=models.CASCADE, null=True, blank=True, related_name="notifications"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    emailed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ("owner", "key")
        ordering = ("-created_at",)

    def __str__(self):
        return self.title_ar

    @property
    def unread(self):
        return self.read_at is None
