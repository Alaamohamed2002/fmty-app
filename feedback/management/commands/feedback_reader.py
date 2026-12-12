"""Give an account the right to read feedback, and nothing else.

    python3 manage.py feedback_reader 969alaa@gmail.com

It turns the account into staff and grants the one permission the read-only pages need
(view_feedback). It does not touch the password, so the person keeps signing in with
whatever they set themselves.
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand, CommandError

User = get_user_model()


class Command(BaseCommand):
    help = "Let one account read the feedback inbox and the admin's feedback list."

    def add_arguments(self, parser):
        parser.add_argument("email")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            raise CommandError(f"No account with the email {email}.")

        user.is_staff = True
        user.save(update_fields=["is_staff"])
        permission = Permission.objects.get(
            codename="view_feedback", content_type__app_label="feedback"
        )
        user.user_permissions.add(permission)
        self.stdout.write(
            self.style.SUCCESS(f"{user.email} can now read feedback (staff, view only).")
        )
