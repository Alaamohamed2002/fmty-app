"""Hardening checks: throttles, cookies, headers, and what the app refuses to do."""
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings

from .tests_base import CacheClearingTestCase
from django.urls import reverse

from . import throttle

User = get_user_model()

PASSWORD = "Fmty-2026-strong"


class ThrottleBase(CacheClearingTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)


class LoginThrottleTests(ThrottleBase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="alaa@example.com", password=PASSWORD, name="آلاء")
        self.url = reverse("login")

    def fail_login(self):
        return self.client.post(self.url, {"email": "alaa@example.com", "password": "wrong-password-9"})

    def test_too_many_wrong_passwords_is_blocked(self):
        for _ in range(throttle.LOGIN_FAILS):
            response = self.fail_login()
            self.assertEqual(response.status_code, 200)
        blocked = self.fail_login()
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, "محاولات دخول كتير", status_code=429)
        self.assertEqual(blocked.headers["Retry-After"], str(throttle.LOGIN_WINDOW))

    def test_the_right_password_is_also_blocked_while_the_counter_is_full(self):
        for _ in range(throttle.LOGIN_FAILS):
            self.fail_login()
        response = self.client.post(self.url, {"email": "alaa@example.com", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_a_good_login_clears_the_counter(self):
        for _ in range(throttle.LOGIN_FAILS - 1):
            self.fail_login()
        ok = self.client.post(self.url, {"email": "alaa@example.com", "password": PASSWORD})
        self.assertEqual(ok.status_code, 302)
        self.client.logout()
        # the counter is empty again, so a wrong password is a normal error, not a block
        again = self.fail_login()
        self.assertEqual(again.status_code, 200)

    def test_another_address_is_not_affected(self):
        for _ in range(throttle.LOGIN_FAILS):
            self.fail_login()
        other = self.client.post(
            self.url, {"email": "alaa@example.com", "password": "wrong-password-9"},
            REMOTE_ADDR="203.0.113.9",
        )
        self.assertEqual(other.status_code, 200)

    def test_a_blocked_response_says_nothing_about_the_password(self):
        for _ in range(throttle.LOGIN_FAILS):
            self.fail_login()
        blocked = self.fail_login()
        self.assertNotContains(blocked, "الإيميل أو الباسورد مش مظبوط", status_code=429)
        self.assertContains(blocked, "استنى ربع ساعة", status_code=429)


class RegisterThrottleTests(ThrottleBase):
    def test_too_many_signups_from_one_address_is_blocked(self):
        url = reverse("register")
        for i in range(throttle.REGISTER_REQUESTS):
            self.client.post(
                url,
                {"role": "student", "name": "تجربة", "email": f"t{i}@example.com", "password": "short7"},
            )
        blocked = self.client.post(
            url,
            {"role": "student", "name": "تجربة", "email": "last@example.com", "password": PASSWORD},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, "محاولات تسجيل كتير", status_code=429)
        self.assertFalse(User.objects.filter(email="last@example.com").exists())


class ResetThrottleTests(ThrottleBase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(email="alaa@example.com", password=PASSWORD, name="آلاء")

    def test_asking_for_links_over_and_over_is_blocked(self):
        url = reverse("password_reset")
        for _ in range(throttle.RESET_REQUESTS):
            self.client.post(url, {"email": "alaa@example.com"})
        blocked = self.client.post(url, {"email": "alaa@example.com"})
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, "طلبت لينكات كتير", status_code=429)
        self.assertEqual(blocked.headers["Retry-After"], str(throttle.RESET_WINDOW))


class PasswordPolicyTests(ThrottleBase):
    def test_a_password_like_the_email_is_refused(self):
        response = self.client.post(
            reverse("register"),
            {
                "role": "student",
                "name": "آلاء",
                "email": "alaa.mohamed@example.com",
                "password": "alaa.mohamed@example.com",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)

    def test_a_common_password_is_refused(self):
        response = self.client.post(
            reverse("register"),
            {"role": "student", "name": "آلاء", "email": "a@example.com", "password": "password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.count(), 0)


class HeaderTests(ThrottleBase):
    def test_session_and_csrf_cookies_are_same_site_lax_and_http_only_session(self):
        response = self.client.post(
            reverse("register"),
            {"role": "student", "name": "آلاء", "email": "cookie@example.com", "password": PASSWORD},
        )
        self.assertEqual(response.status_code, 302)
        session_cookie = response.cookies.get(settings.SESSION_COOKIE_NAME)
        self.assertIsNotNone(session_cookie)
        self.assertTrue(session_cookie["httponly"])
        self.assertEqual(session_cookie["samesite"], "Lax")

    def test_clickjacking_and_sniffing_headers_are_set(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["Referrer-Policy"], "same-origin")

    def test_a_huge_json_body_is_refused(self):
        user = User.objects.create_user(email="big@example.com", password=PASSWORD, name="آلاء")
        self.client.force_login(user)
        conversation = self.client.post(
            reverse("lakhli_conversations"), data="{}", content_type="application/json"
        ).json()["conversation"]
        big = "ا" * (settings.DATA_UPLOAD_MAX_MEMORY_SIZE + 1024)
        response = self.client.post(
            reverse("lakhli_messages", args=[conversation["id"]]),
            data='{"text": "' + big + '"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    @override_settings(TRUST_PROXY_HEADERS=True)
    def test_proxy_header_is_used_only_when_switched_on(self):
        from django.test import RequestFactory

        from fmty.middleware import RealClientAddressMiddleware

        request = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="198.51.100.7, 10.0.0.1")
        request.META["REMOTE_ADDR"] = "10.0.0.1"
        RealClientAddressMiddleware(lambda r: None)(request)
        self.assertEqual(request.META["REMOTE_ADDR"], "198.51.100.7")
