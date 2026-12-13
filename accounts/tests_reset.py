"""Password reset, end to end, with the email captured in memory.

Nothing is sent anywhere: the test runner swaps in the locmem email backend, and the
local runserver prints the mail in its console (see FMTY_EMAIL_BACKEND).
"""
import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings

from .tests_base import CacheClearingTestCase
from django.urls import reverse

User = get_user_model()

OLD = "Fmty-2026-strong"
NEW = "Fmty-2026-newpass"
LINK = re.compile(r"http://testserver(/password-reset/[^\s]+)")


class ResetPageTests(CacheClearingTestCase):
    def test_pages_render_and_stay_out_of_search(self):
        for name in ("password_reset", "password_reset_done", "password_reset_complete"):
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers.get("X-Robots-Tag"), "noindex")
                self.assertContains(response, 'name="robots" content="noindex"')

    def test_the_login_card_links_to_the_reset_page(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, f'href="{reverse("password_reset")}"')
        self.assertNotContains(response, "data-soon")

    def test_reset_page_offers_the_way_back_to_login(self):
        response = self.client.get(reverse("password_reset"))
        self.assertContains(response, f'href="{reverse("login")}"')

    def test_reset_post_needs_csrf(self):
        client = self.client_class(enforce_csrf_checks=True)
        response = client.post(reverse("password_reset"), {"email": "alaa@example.com"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(len(mail.outbox), 0)


class ResetWithoutMailTests(CacheClearingTestCase):
    """No mail backend: the pages must not claim a link was sent."""

    def test_the_form_page_says_recovery_is_not_available(self):
        response = self.client.get(reverse("password_reset"))
        self.assertContains(response, "استرجاع الباسورد بالإيميل مش متاح دلوقتي")
        self.assertNotContains(response, "وهنبعتلك لينك")
        self.assertContains(response, f'href="{reverse("feedback_page")}"')
        self.assertContains(response, 'id="reset-form"')

    def test_posting_never_claims_a_message_was_sent(self):
        response = self.client.post(reverse("password_reset"), {"email": "alaa@example.com"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "مفيش إيميل اتبعت")
        self.assertNotContains(response, "بعتنا اللينك")
        self.assertNotContains(response, "هتلاقي رسالة")
        self.assertEqual(len(mail.outbox), 0)

    def test_the_done_page_on_its_own_also_tells_the_truth(self):
        response = self.client.get(reverse("password_reset_done"))
        self.assertContains(response, "الإيميل مش متاح دلوقتي")
        self.assertNotContains(response, "بعتنا اللينك")


@override_settings(EMAIL_DELIVERS=True)
class ResetFlowTests(CacheClearingTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="alaa@example.com", password=OLD, name="آلاء")
        mail.outbox.clear()

    def request_link(self, email="alaa@example.com"):
        return self.client.post(reverse("password_reset"), {"email": email})

    def link_from_mail(self):
        body = mail.outbox[0].body
        match = LINK.search(body)
        self.assertIsNotNone(match, "الرسالة لازم يكون فيها لينك")
        return match.group(1)

    def test_known_email_gets_one_arabic_email_with_a_link(self):
        response = self.request_link()
        self.assertRedirects(response, reverse("password_reset_done"), fetch_redirect_response=False)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["alaa@example.com"])
        self.assertIn("FMTY", message.subject)
        self.assertIn("الباسورد", message.subject)
        self.assertIn("آلاء", message.body)
        self.assertIn("/password-reset/", message.body)
        self.assertIn("٣ ساعات", message.body)

    def test_unknown_email_looks_exactly_the_same_and_sends_nothing(self):
        unknown = self.request_link(email="nobody@example.com")
        self.assertEqual(len(mail.outbox), 0)
        self.assertRedirects(unknown, reverse("password_reset_done"), fetch_redirect_response=False)
        self.assertEqual(unknown.status_code, 302)

    def test_inactive_account_gets_no_mail(self):
        self.user.is_active = False
        self.user.save()
        self.request_link()
        self.assertEqual(len(mail.outbox), 0)

    def test_full_reset_changes_the_password(self):
        self.request_link()
        link = self.link_from_mail()

        landing = self.client.get(link)
        self.assertEqual(landing.status_code, 302)  # token goes into the session, URL cleaned
        form_page = self.client.get(landing["Location"])
        self.assertEqual(form_page.status_code, 200)
        self.assertTrue(form_page.context["validlink"])
        self.assertContains(form_page, 'name="new_password1"')

        done = self.client.post(
            landing["Location"], {"new_password1": NEW, "new_password2": NEW}
        )
        self.assertRedirects(done, reverse("password_reset_complete"), fetch_redirect_response=False)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW))
        self.assertFalse(self.user.check_password(OLD))

    def test_can_log_in_with_the_new_password_and_not_the_old(self):
        self.request_link()
        link = self.link_from_mail()
        landing = self.client.get(link)
        self.client.post(landing["Location"], {"new_password1": NEW, "new_password2": NEW})

        self.client.logout()
        old_try = self.client.post(reverse("login"), {"email": "alaa@example.com", "password": OLD})
        self.assertEqual(old_try.status_code, 200)
        self.assertContains(old_try, "الإيميل أو الباسورد مش مظبوط")

        new_try = self.client.post(reverse("login"), {"email": "alaa@example.com", "password": NEW})
        self.assertRedirects(new_try, reverse("home"), fetch_redirect_response=False)

    def test_the_link_works_once(self):
        self.request_link()
        link = self.link_from_mail()
        landing = self.client.get(link)
        self.client.post(landing["Location"], {"new_password1": NEW, "new_password2": NEW})

        again = self.client.get(link, follow=True)
        self.assertFalse(again.context["validlink"])
        self.assertContains(again, "اللينك ده ما بقاش شغال")

    def test_a_made_up_token_shows_the_invalid_link_page(self):
        self.request_link()
        link = self.link_from_mail()
        base, _, _ = link.rstrip("/").rpartition("/")  # keep the real uid, break the token
        broken = f"{base}/abc123-def456/"
        response = self.client.get(broken, follow=True)
        self.assertFalse(response.context["validlink"])

    def test_two_different_passwords_are_refused(self):
        self.request_link()
        landing = self.client.get(self.link_from_mail())
        response = self.client.post(
            landing["Location"], {"new_password1": NEW, "new_password2": NEW + "x"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD))

    def test_a_weak_password_is_refused(self):
        self.request_link()
        landing = self.client.get(self.link_from_mail())
        response = self.client.post(
            landing["Location"], {"new_password1": "12345678", "new_password2": "12345678"}
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(OLD))

    def test_the_email_never_contains_the_password(self):
        self.request_link()
        self.assertNotIn(OLD, mail.outbox[0].body)
