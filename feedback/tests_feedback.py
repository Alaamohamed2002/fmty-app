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
