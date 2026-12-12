"""خطة اليوم: her day, kept on her account.

Only the free windows she set are stored here. The tasks themselves live in one list
(board.BoardTask) shared with the board, so a task written in either place is the same
task. The plan is laid out again from the windows and her open tasks every time, so a
stored row can never drift from the rules in planner.py.
"""
from django.conf import settings
from django.db import models


class DayPlan(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="day_plan"
    )
    windows = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def as_dict(self):
        return {"windows": self.windows}
