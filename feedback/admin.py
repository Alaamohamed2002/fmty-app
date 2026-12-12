"""So Alaa can read what people said, newest first, and search it."""
from django.contrib import admin

from .models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("created_at", "name", "short_message", "page", "user")
    list_filter = ("created_at", "page")
    search_fields = ("name", "message", "page")
    readonly_fields = ("created_at", "user")
    ordering = ("-created_at",)

    @admin.display(description="الرسالة")
    def short_message(self, obj):
        return obj.message[:80]
