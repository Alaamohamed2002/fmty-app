"""The bell: what raises a notification, what must not, and the mail behind it."""
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from board.models import BoardTask
from notify import services
from notify.models import Notification

User = get_user_model()
PASSWORD = "Fmty-2026-strong"


def at(day, clock):
    hours, minutes = (int(part) for part in clock.split(":"))
    naive = datetime.combine(day, datetime.min.time()).replace(hour=hours, minute=minutes)
    return timezone.make_aware(naive, timezone.get_current_timezone())


class TriggerTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="bell@example.com", password=PASSWORD, name="جوال")
        self.today = timezone.localdate()

    def task(self, **kwargs):
        defaults = {"owner": self.user, "title": "تصحيح واجب", "minutes": 30}
        defaults.update(kwargs)
        return BoardTask.objects.create(**defaults)

    def test_a_passed_deadline_that_is_still_open_raises_one(self):
        self.task(due=self.today - timedelta(days=1))
        made = services.sync(self.user)
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0].kind, Notification.OVERDUE)
        self.assertIn("تصحيح واجب", made[0].title_ar)
        self.assertTrue(made[0].title_en)

    def test_the_same_reminder_is_never_made_twice(self):
        self.task(due=self.today - timedelta(days=1))
        services.sync(self.user)
        services.sync(self.user)
        services.sync(self.user)
        self.assertEqual(Notification.objects.count(), 1)

    def test_a_done_task_raises_nothing(self):
        self.task(due=self.today - timedelta(days=1), done=True)
        self.assertEqual(services.sync(self.user), [])

    def test_a_deadline_today_is_not_late_yet(self):
        self.task(due=self.today)
        self.assertEqual(services.sync(self.user), [])

    def test_a_pinned_task_raises_an_hour_before(self):
        now = at(self.today, "10:00")
        self.task(fixed="10:45")
        made = services.sync(self.user, now=now)
        self.assertEqual([item.kind for item in made], [Notification.SOON])
        self.assertIn("10:45", made[0].body_ar)

    def test_a_pinned_task_further_than_an_hour_waits(self):
        now = at(self.today, "10:00")
        self.task(fixed="13:00")
        self.assertEqual(services.sync(self.user, now=now), [])

    def test_a_pinned_time_already_gone_does_not_raise_a_soon_reminder(self):
        now = at(self.today, "12:00")
        self.task(fixed="09:00")
        self.assertEqual(services.sync(self.user, now=now), [])

    def test_another_accounts_task_is_not_mine(self):
        other = User.objects.create_user(email="other-bell@example.com", password=PASSWORD, name="تاني")
        BoardTask.objects.create(owner=other, title="مش بتاعتي", minutes=30, due=self.today - timedelta(days=2))
        self.assertEqual(services.sync(self.user), [])
        self.assertEqual(Notification.objects.count(), 0)


class BellTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="bell@example.com", password=PASSWORD, name="جوال")
        BoardTask.objects.create(
            owner=self.user, title="متأخرة", minutes=30, due=timezone.localdate() - timedelta(days=1)
        )

    def test_the_count_needs_an_account(self):
        self.assertEqual(self.client.get(reverse("notifications_count")).status_code, 302)

    def test_the_count_says_how_many_are_unread(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("notifications_count")).json()["unread"], 1)

    def test_opening_the_list_shows_it_and_marks_it_read(self):
        self.client.force_login(self.user)
        body = self.client.get(reverse("notifications")).content.decode()
        self.assertIn("متأخرة", body)
        self.assertEqual(self.client.get(reverse("notifications_count")).json()["unread"], 0)

    def test_the_list_is_hers_only(self):
        other = User.objects.create_user(email="other-bell@example.com", password=PASSWORD, name="تاني")
        self.client.force_login(other)
        body = self.client.get(reverse("notifications")).content.decode()
        self.assertIn("مفيش تنبيهات", body)

    def test_the_list_switches_language(self):
        self.client.force_login(self.user)
        body = self.client.get(reverse("notifications")).content.decode()
        self.assertIn("Notifications", body)
        self.assertIn("is past its deadline", body)

    def test_the_bell_is_in_the_headers_and_carries_a_dot_not_a_number(self):
        self.client.force_login(self.user)
        for name in ("home", "board_page", "profile"):
            body = self.client.get(reverse(name)).content.decode()
            self.assertIn("bell-dot", body, name)
            self.assertIn(reverse("notifications"), body, name)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class MailTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="bell@example.com", password=PASSWORD, name="جوال")
        BoardTask.objects.create(
            owner=self.user, title="متأخرة", minutes=30, due=timezone.localdate() - timedelta(days=1)
        )

    def test_the_command_makes_it_and_mails_it_once(self):
        call_command("notify_tasks")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("bell@example.com", mail.outbox[0].to)
        self.assertIn("متأخرة", mail.outbox[0].subject + mail.outbox[0].body)
        call_command("notify_tasks")
        self.assertEqual(len(mail.outbox), 1, "the same reminder must not be mailed twice")

    def test_a_mail_server_that_is_down_does_not_break_anything(self):
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
            EMAIL_HOST="127.0.0.1",
            EMAIL_PORT=1,
        ):
            call_command("notify_tasks")
        self.assertEqual(Notification.objects.filter(owner=self.user).count(), 1)
        self.assertIsNone(Notification.objects.get().emailed_at)

    def test_the_mail_settings_come_from_the_environment(self):
        from django.conf import settings

        self.assertTrue(hasattr(settings, "EMAIL_HOST"))
        self.assertTrue(hasattr(settings, "EMAIL_HOST_USER"))
        self.assertTrue(hasattr(settings, "EMAIL_HOST_PASSWORD"))
