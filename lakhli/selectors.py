"""Every read of لخصلي data goes through here, always scoped to one user.

A missing row and a row that belongs to someone else look the same to the caller:
both come back as None, and the view answers 404. That way the API cannot be used to
find out whether another account has a conversation or a summary.
"""
from .models import Conversation, SavedSummary


def conversations_for(user):
    return Conversation.objects.filter(owner=user)


def conversation_for(user, pk):
    return conversations_for(user).filter(pk=pk).first()


def summaries_for(user):
    return SavedSummary.objects.filter(owner=user)


def summary_for(user, pk):
    return summaries_for(user).filter(pk=pk).first()
