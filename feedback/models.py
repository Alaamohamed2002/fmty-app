"""رأيك: what people say about the app, saved so Alaa can read it in the admin."""
from django.conf import settings
from django.db import models


class Feedback(models.Model):
    name = models.CharField(max_length=80, blank=True, default="")
    message = models.TextField(max_length=2000)
    page = models.CharField(max_length=200, blank=True, default="")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="feedback",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "رأي"
        verbose_name_plural = "آراء"

    def __str__(self):
        who = self.name or "بدون اسم"
        return f"{who}: {self.message[:40]}"
