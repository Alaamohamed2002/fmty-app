"""رأيك: the form saves what people send, and Alaa can read it in the admin."""
from django.contrib.auth import get_user_model
from django.contrib import admin
from django.test import TestCase
from django.urls import reverse

from .models import Feedback

User = get_user_model()


class FeedbackFormTests(TestCase):
    def test_the_page_opens_without_an_account(self):
        response = self.client.get(reverse("feedback_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "رأيك")

    def test_a_message_is_saved_with_the_page_it_came_from(self):
        response = self.client.post(
            reverse("feedback_page"),
            {"name": "لولو", "message": "خطة اليوم مش بتفتح", "page": "خطة اليوم"},
        )
        self.assertEqual(response.status_code, 200)
        row = Feedback.objects.get()
        self.assertEqual(row.name, "لولو")
        self.assertEqual(row.message, "خطة اليوم مش بتفتح")
        self.assertEqual(row.page, "خطة اليوم")
        self.assertIsNone(row.user)
        self.assertContains(response, "وصلنا")

    def test_the_name_is_optional(self):
        self.client.post(reverse("feedback_page"), {"message": "ملاحظة"})
        row = Feedback.objects.get()
        self.assertEqual(row.name, "")
        self.assertEqual(row.message, "ملاحظة")

    def test_an_empty_message_is_refused(self):
        response = self.client.post(reverse("feedback_page"), {"message": "   "})
        self.assertEqual(Feedback.objects.count(), 0)
        self.assertContains(response, "اكتبي رأيك الأول")

    def test_a_message_that_is_too_long_is_refused(self):
        response = self.client.post(reverse("feedback_page"), {"message": "ا" * 2001})
        self.assertEqual(Feedback.objects.count(), 0)
        self.assertContains(response, "طويل أوي")

    def test_a_signed_in_person_is_tied_to_their_row(self):
        user = User.objects.create_user(email="fb@example.com", password="Fmty-2026-strong", name="فب")
        self.client.force_login(user)
        self.client.post(reverse("feedback_page"), {"message": "تمام"})
        self.assertEqual(Feedback.objects.get().user, user)

    def test_the_page_is_reachable_from_the_landing_page(self):
        html = self.client.get(reverse("home")).content.decode()
        self.assertIn(reverse("feedback_page"), html)

    def test_the_admin_lists_it(self):
        self.assertIn(Feedback, admin.site._registry)
        self.client.post(reverse("feedback_page"), {"message": "حاجة"})
        row = Feedback.objects.get()
        self.assertIn("حاجة", str(row))

    def test_the_newest_comes_first(self):
        Feedback.objects.create(message="الأول")
        Feedback.objects.create(message="التاني")
        self.assertEqual([row.message for row in Feedback.objects.all()], ["التاني", "الأول"])


class FeedbackAdminTests(TestCase):
    def test_an_admin_can_open_the_list_and_read_a_message(self):
        boss = User.objects.create_superuser(
            email="boss@example.com", password="Fmty-2026-strong", name="بوس"
        )
        Feedback.objects.create(name="لولو", message="المصحف جميل", page="المصحف")
        self.client.force_login(boss)
        response = self.client.get(reverse("admin:feedback_feedback_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "المصحف جميل")
        detail = self.client.get(reverse("admin:feedback_feedback_change", args=[Feedback.objects.get().id]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "المصحف جميل")


class InboxTests(TestCase):
    """The read-only inbox: signed in, staff only, newest first, nothing to edit."""

    def setUp(self):
        self.boss = User.objects.create_user(
            email="boss@example.com", password="Fmty-2026-strong", name="بوس", is_staff=True
        )
        self.plain = User.objects.create_user(
            email="plain@example.com", password="Fmty-2026-strong", name="عادي"
        )

    def test_a_signed_out_visitor_is_sent_to_sign_in(self):
        response = self.client.get(reverse("feedback_inbox"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_a_signed_in_person_who_is_not_staff_cannot_read_other_peoples_words(self):
        self.client.force_login(self.plain)
        response = self.client.get(reverse("feedback_inbox"))
        self.assertIn(response.status_code, (302, 403))

    def test_staff_read_it_newest_first_with_every_field(self):
        Feedback.objects.create(name="لولو", message="الأول", page="المصحف")
        Feedback.objects.create(name="", message="التاني", page="خطة اليوم")
        self.client.force_login(self.boss)
        response = self.client.get(reverse("feedback_inbox"))
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn("لولو", body)
        self.assertIn("المصحف", body)
        self.assertIn("بدون اسم", body)
        self.assertLess(body.index("التاني"), body.index("الأول"))

    def test_there_is_nothing_to_edit_on_the_page(self):
        Feedback.objects.create(message="حاجة")
        self.client.force_login(self.boss)
        body = self.client.get(reverse("feedback_inbox")).content.decode()
        self.assertNotIn("<form", body)
        self.assertNotIn("<textarea", body)

    def test_the_form_page_points_staff_at_the_inbox(self):
        self.client.force_login(self.boss)
        self.assertContains(self.client.get(reverse("feedback_page")), reverse("feedback_inbox"))
        self.client.force_login(self.plain)
        self.assertNotContains(self.client.get(reverse("feedback_page")), reverse("feedback_inbox"))


class ReaderCommandTests(TestCase):
    def test_the_command_makes_one_account_a_read_only_reader(self):
        from django.core.management import call_command

        person = User.objects.create_user(email="reader@example.com", password="Fmty-2026-strong", name="قارئة")
        call_command("feedback_reader", "reader@example.com")
        person.refresh_from_db()
        self.assertTrue(person.is_staff)
        self.assertFalse(person.is_superuser)
        self.assertEqual(
            list(person.user_permissions.values_list("codename", flat=True)), ["view_feedback"]
        )
        self.assertTrue(person.has_usable_password())

    def test_an_unknown_email_is_refused(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError

        with self.assertRaises(CommandError):
            call_command("feedback_reader", "nobody@example.com")
