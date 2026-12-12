"""Sending the same reminders by mail.

The backend and the account come from settings, which read them from the environment, so
the host she deploys to can use its own SMTP without a line changing in the repo. Locally
nothing is configured, so Django's console backend prints the mail instead of sending it
and the app still works.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger(__name__)


def send_new(user, notifications):
    """Email the notifications that have not been emailed yet. Returns how many went out."""
    fresh = [item for item in notifications if item.emailed_at is None]
    if not fresh or not user.email:
        return 0

    subject = "FMTY — عندك تنبيهات جديدة" if len(fresh) > 1 else f"FMTY — {fresh[0].title_ar}"
    lines = "\n".join(f"- {item.title_ar} — {item.body_ar}" for item in fresh)
    body = "\n".join(
        [
            "التنبيهات دي على مهامك:",
            lines,
            "",
            "تفتحيهم من هنا: " + settings.SITE_URL.rstrip("/") + "/notifications/",
        ]
    )
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
    except Exception:  # a mail server that is down must not break the bell
        logger.exception("FMTY notification email failed for %s", user.email)
        return 0

    now = timezone.now()
    for item in fresh:
        item.emailed_at = now
        item.save(update_fields=["emailed_at"])
    return len(fresh)
