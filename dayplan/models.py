"""خطة اليوم: her day, kept on her account.

Only what she typed is stored: the free windows she set and the tasks with their
lengths. The plan itself is laid out again from those two things, so the stored row can
never drift from the rules in planner.py.
"""
from django.conf import settings
from django.db import models


class DayPlan(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="day_plan"
    )
    windows = models.JSONField(default=list, blank=True)
    tasks = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def as_dict(self):
        return {"windows": self.windows, "tasks": self.tasks}
