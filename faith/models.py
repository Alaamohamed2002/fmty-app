"""The bits of the religious section that belong to her account.

The text itself is bundled with the code (faith/data/quran.json), not stored here. What
lives in the database is only hers: the links she saved for «خدلك بريك», and the days she
played a game, which is what the streak is counted from.
"""
from django.conf import settings
from django.db import models


class BreakLink(models.Model):
    """A podcast or video she wants to come back to on her break."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="break_links"
    )
    title = models.CharField(max_length=120)
    url = models.URLField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def as_dict(self):
        return {"id": self.id, "title": self.title, "url": self.url}


class PlayDay(models.Model):
    """One row per day she finished the daily challenge, which is what a streak is."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="play_days"
    )
    day = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("owner", "day")
        ordering = ("-day",)


def streak_for(user, today):
    """How many days in a row, counting back from today (or from yesterday if today is
    still open)."""
    days = set(PlayDay.objects.filter(owner=user).values_list("day", flat=True))
    if not days:
        return 0
    start = today if today in days else None
    if start is None:
        from datetime import timedelta

        start = today - timedelta(days=1)
        if start not in days:
            return 0
    count = 0
    from datetime import timedelta

    cursor = start
    while cursor in days:
        count += 1
        cursor -= timedelta(days=1)
    return count
