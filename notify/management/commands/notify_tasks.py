"""Make the notifications and mail them.

Run it from cron on the host, as often as she likes:

    */15 * * * * cd /path/to/fmty && python3 manage.py notify_tasks

It looks at every account's own open tasks, creates anything new, and emails whatever has
not been emailed yet.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from notify import services
from notify.mailer import send_new

User = get_user_model()


class Command(BaseCommand):
    help = "Create task notifications for every account and email the new ones."

    def handle(self, *args, **options):
        made_total = 0
        sent_total = 0
        for user in User.objects.filter(is_active=True):
            made = services.sync(user)
            made_total += len(made)
            sent_total += send_new(user, made)
        self.stdout.write(
            self.style.SUCCESS(f"{made_total} notification(s) made, {sent_total} emailed.")
        )
