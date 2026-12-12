"""حسابي: her details, and changing her own password."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from django.urls import reverse

User = get_user_model()
PASSWORD = "Fmty-2026-strong"


class ProfilePageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="profile@example.com", password=PASSWORD, name="لمى", role="teacher"
        )

    def test_the_page_needs_an_account(self):
        response = self.client.get(reverse("profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])

    def test_it_shows_her_name_email_role_and_the_day_she_joined(self):
        self.client.force_login(self.user)
        body = self.client.get(reverse("profile")).content.decode()
        self.assertIn("لمى", body)
        self.assertIn("profile@example.com", body)
        self.assertIn("مدرس", body)
        self.assertIn(
            timezone.localtime(self.user.date_joined).strftime("%Y-%m-%d"), body
        )

    def test_a_student_reads_student(self):
        student = User.objects.create_user(email="student@example.com", password=PASSWORD, name="سارة")
        self.client.force_login(student)
        body = self.client.get(reverse("profile")).content.decode()
        self.assertIn("طالب", body)

    def test_the_page_switches_language(self):
        self.client.force_login(self.user)
        body = self.client.get(reverse("profile")).content.decode()
        for english in ("My account", "Name", "Email", "Account type", "Change the password"):
            self.assertIn(english, body)


class ChangePasswordTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="profile@example.com", password=PASSWORD, name="لمى"
        )
        self.client.force_login(self.user)

    def post(self, **data):
        return self.client.post(reverse("change_password"), data)

    def test_a_wrong_current_password_is_refused(self):
        response = self.post(current_password="wrong-one-1", new_password="Another-2026-x", confirm_password="Another-2026-x")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "الباسورد الحالي مش مظبوط")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_a_mismatch_is_refused(self):
        response = self.post(current_password=PASSWORD, new_password="Another-2026-x", confirm_password="Different-2026-y")
        self.assertContains(response, "مش زي بعض")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_a_short_password_is_refused(self):
        response = self.post(current_password=PASSWORD, new_password="short1", confirm_password="short1")
        self.assertContains(response, "٨ حروف")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_the_same_password_is_refused(self):
        response = self.post(current_password=PASSWORD, new_password=PASSWORD, confirm_password=PASSWORD)
        self.assertContains(response, "مختلف عن القديم")

    def test_a_good_change_works_and_keeps_her_signed_in(self):
        response = self.post(
            current_password=PASSWORD,
            new_password="Another-2026-strong",
            confirm_password="Another-2026-strong",
        )
        self.assertContains(response, "الباسورد اتغيّر")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Another-2026-strong"))
        # the session still works, so she is not thrown out by her own change
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)

    def test_a_signed_out_visitor_cannot_change_anything(self):
        self.client.logout()
        response = self.client.post(
            reverse("change_password"),
            {"current_password": PASSWORD, "new_password": "Another-2026-x", "confirm_password": "Another-2026-x"},
        )
        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))
