from django.contrib import admin

from .models import Conversation, Message, SavedSummary


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("role", "text", "length", "engine", "is_placeholder", "created_at")
    can_delete = False


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "source_kind", "created_at", "updated_at")
    list_filter = ("source_kind",)
    search_fields = ("title", "owner__email")
    readonly_fields = ("created_at", "updated_at")
    inlines = [MessageInline]


@admin.register(SavedSummary)
class SavedSummaryAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "length", "engine", "created_at")
    list_filter = ("length",)
    search_fields = ("title", "owner__email")
    readonly_fields = ("created_at",)
