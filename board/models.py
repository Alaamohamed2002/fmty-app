"""Her tasks: one list, shared by the board and the day plan.

Each task is hers: a title, a priority she picks, a deadline if she sets one, how long
it takes, and a time she pinned it to if it has to happen then. The board's column is
worked out, never stored: a task whose deadline has passed and that is still open
belongs in Overdue, not in its priority column. The day plan reads the same rows, so a
task she writes in one place is the same task in the other.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

PRIORITIES = ("high", "medium", "low")
COLUMNS = ("high", "medium", "low", "overdue")


class BoardTask(models.Model):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    PRIORITY_CHOICES = (
        (HIGH, "عالية"),
        (MEDIUM, "متوسطة"),
        (LOW, "منخفضة"),
    )

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="board_tasks"
    )
    title = models.CharField(max_length=120)
    notes = models.CharField(max_length=400, blank=True, default="")
    priority = models.CharField(max_length=6, choices=PRIORITY_CHOICES, default=MEDIUM)
    due = models.DateField(null=True, blank=True)
    minutes = models.PositiveSmallIntegerField(default=30)
    fixed = models.CharField(max_length=5, blank=True, default="")
    done = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("done", "due", "-updated_at")

    def __str__(self):
        return self.title

    @property
    def is_overdue(self):
        return bool(not self.done and self.due and self.due < timezone.localdate())

    @property
    def column(self):
        return "overdue" if self.is_overdue else self.priority

    def as_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "notes": self.notes,
            "priority": self.priority,
            "due": self.due.isoformat() if self.due else "",
            "minutes": self.minutes,
            "fixed": self.fixed,
            "done": self.done,
            "overdue": self.is_overdue,
            "column": self.column,
        }
