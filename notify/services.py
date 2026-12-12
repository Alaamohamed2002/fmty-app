"""Working out what is worth a bell, and sending it by mail.

Only her own tasks, only her own account. Two things raise a notification:

  * a task whose deadline has passed while it is still open;
  * a task pinned to a time that is coming up within the next hour, so the reminder
    arrives before the time, not after it.

Nothing here writes to a task, and a task marked done stops raising anything.
"""
from datetime import datetime, time, timedelta

from django.utils import timezone

from board.models import BoardTask

from .models import Notification

SOON_MINUTES = 60


def _at(day, clock_text):
    hours, minutes = (int(part) for part in clock_text.split(":"))
    naive = datetime.combine(day, time(hour=hours, minute=minutes))
    return timezone.make_aware(naive, timezone.get_current_timezone())


def sync(user, now=None):
    """Create the notifications this person should have right now. Returns the new ones."""
    now = now or timezone.now()
    today = timezone.localdate()
    made = []

    for task in BoardTask.objects.filter(owner=user, done=False):
        if task.due and task.due < today:
            key = f"overdue:{task.id}:{task.due.isoformat()}"
            notification, created = Notification.objects.get_or_create(
                owner=user,
                key=key,
                defaults={
                    "kind": Notification.OVERDUE,
                    "task": task,
                    "title_ar": f"«{task.title}» فات معادها",
                    "title_en": f"“{task.title}” is past its deadline",
                    "body_ar": f"المهمة كانت مستحقة يوم {task.due.isoformat()} ولسه مفتوحة.",
                    "body_en": f"It was due on {task.due.isoformat()} and is still open.",
                },
            )
            if created:
                made.append(notification)

        if task.fixed:
            try:
                starts = _at(today, task.fixed)
            except (ValueError, TypeError):
                continue
            if now <= starts <= now + timedelta(minutes=SOON_MINUTES):
                key = f"soon:{task.id}:{today.isoformat()}:{task.fixed}"
                notification, created = Notification.objects.get_or_create(
                    owner=user,
                    key=key,
                    defaults={
                        "kind": Notification.SOON,
                        "task": task,
                        "title_ar": f"«{task.title}» بعد شوية",
                        "title_en": f"“{task.title}” is coming up",
                        "body_ar": f"وقتها الثابت {task.fixed}.",
                        "body_en": f"Its fixed time is {task.fixed}.",
                    },
                )
                if created:
                    made.append(notification)

    return made


def unread_count(user):
    return Notification.objects.filter(owner=user, read_at__isnull=True).count()


def mark_all_read(user, now=None):
    return Notification.objects.filter(owner=user, read_at__isnull=True).update(
        read_at=now or timezone.now()
    )
