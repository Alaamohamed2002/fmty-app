"""نوتس: her own notebook.

A note is hers: a title, a body she can write or edit freely, and — when it came from a
لخصلي summary — the lesson name and the day that summary was made, so she can tell where
it came from later.
"""
from django.conf import settings
from django.db import models


class Note(models.Model):
    FREE = "free"
    SUMMARY = "summary"
    SOURCES = ((FREE, "مكتوبة"), (SUMMARY, "من ملخص"))

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notes"
    )
    title = models.CharField(max_length=160)
    body = models.TextField(blank=True, default="")
    source = models.CharField(max_length=10, choices=SOURCES, default=FREE)
    lesson = models.CharField(max_length=160, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)

    def __str__(self):
        return self.title

    def as_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "body": self.body,
            "source": self.source,
            "lesson": self.lesson,
            "updated": self.updated_at.strftime("%Y-%m-%d"),
        }
